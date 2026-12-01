//! Read-only Linux/OpenVR observer for the Alpha baseline.
mod frames;
mod process;
use serde::Deserialize;
use serde_json::json;
use std::{
    error::Error,
    fs::{self, File},
    io::{BufReader, Read, Seek, SeekFrom},
    os::unix::fs::{FileExt, MetadataExt},
    path::{Path, PathBuf},
    thread,
    time::{Duration, Instant},
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn read(path: impl AsRef<Path>) -> Result<String> {
    let p = path.as_ref();
    Ok(fs::read_to_string(p).map_err(|e| format!("{}: {e}", p.display()))?)
}
fn attr(p: &Path, key: &str) -> Result<i64> {
    let path = p.join(key);
    Ok(read(&path)?
        .trim()
        .parse()
        .map_err(|e| format!("{}: {e}", path.display()))?)
}
fn clock(id: libc::clockid_t) -> Result<f64> {
    let mut t = std::mem::MaybeUninit::uninit();
    // clock_gettime initializes t on success.
    if unsafe { libc::clock_gettime(id, t.as_mut_ptr()) } != 0 {
        return Err(std::io::Error::last_os_error().into());
    }
    let t = unsafe { t.assume_init() };
    Ok(t.tv_sec as f64 + t.tv_nsec as f64 / 1e9)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    window_seconds: u32,
    gpu_pids: Vec<u32>,
    observer_pid: i32,
    #[serde(deserialize_with = "Option::<PathBuf>::deserialize")]
    measured_charger: Option<PathBuf>,
    batteries: Vec<PathBuf>,
    history_log: PathBuf,
}

impl Config {
    fn check(&self, resources_only: bool) -> Result<()> {
        if self.window_seconds == 0
            || self.gpu_pids.is_empty()
            || self.gpu_pids.contains(&0)
            || self.batteries.is_empty()
            || (!resources_only && self.observer_pid <= 0)
        {
            return Err("require nonzero window, positive PIDs and at least one battery".into());
        }
        if resources_only && (self.observer_pid != 0 || !self.history_log.as_os_str().is_empty()) {
            return Err(
                "resource-only mode requires observer_pid=0 and an empty history_log".into(),
            );
        }
        if let Some(supply) = &self.measured_charger {
            if read(supply.join("type"))?.trim() == "Battery" {
                return Err("input meter refers to a battery".into());
            }
        }
        for (i, b) in self.batteries.iter().enumerate() {
            if read(b.join("type"))?.trim() != "Battery" {
                return Err(format!("{} is not a battery", b.display()).into());
            }
            let path = b.canonicalize()?;
            for p in &self.batteries[..i] {
                if path == p.canonicalize()? {
                    return Err("duplicate battery supply".into());
                }
            }
        }
        Ok(())
    }
    fn power(&self) -> Result<(Option<f64>, f64)> {
        let watts = |p: &Path| -> Result<f64> {
            let uv = attr(p, "voltage_now")?;
            if uv <= 0 {
                return Err(format!("{} has no positive measured voltage", p.display()).into());
            }
            Ok(uv as f64 * attr(p, "current_now")? as f64 / 1e12)
        };
        let input = if let Some(meter) = &self.measured_charger {
            let value = match attr(meter, "online")? {
                0 => 0.0,
                1 => watts(meter)?,
                _ => return Err("invalid charger online state".into()),
            };
            if value < 0.0 {
                return Err("negative input power on the selected charger".into());
            }
            Some(value)
        } else {
            None
        };
        let mut drain = 0.0;
        for b in &self.batteries {
            drain -= watts(b)?;
        }
        Ok((input, drain))
    }
}

fn last_batch_offset(history: &File) -> Result<u64> {
    let mut end = history.metadata()?.len();
    let mut newlines = 0;
    let mut block = [0; 4096];
    while end > 0 {
        let start = end.saturating_sub(block.len() as u64);
        let bytes = &mut block[..(end - start) as usize];
        history.read_exact_at(bytes, start)?;
        for (i, &byte) in bytes.iter().enumerate().rev() {
            if byte == b'\n' {
                newlines += 1;
                if newlines == 2 {
                    return Ok(start + i as u64 + 1);
                }
            }
        }
        end = start;
    }
    Ok(0)
}

fn capture(cfg: Config, resources_only: bool) -> Result<serde_json::Value> {
    cfg.check(resources_only)?;
    let observation = if resources_only {
        None
    } else {
        let observer = PathBuf::from(format!("/proc/{}", cfg.observer_pid));
        let mut history = File::open(&cfg.history_log).map_err(|e| format!("history log: {e}"))?;
        let log = history.metadata()?;
        let stdout = fs::metadata(observer.join("fd/1"))?;
        if !log.is_file()
            || log.dev() != stdout.dev()
            || log.ino() != stdout.ino()
            || read(observer.join("comm"))?.trim() != "lumen-timing"
        {
            return Err(
                "history_log must be the live lumen-timing observer's regular stdout file".into(),
            );
        }
        let mut observer_clock = 0;
        let err = unsafe { libc::clock_getcpuclockid(cfg.observer_pid, &mut observer_clock) };
        if err != 0 {
            return Err(std::io::Error::from_raw_os_error(err).into());
        }

        // Include the preceding complete batch to check continuity at the entrance.
        let pos = last_batch_offset(&history)?;
        history.seek(SeekFrom::Start(pos))?;
        let observer_begin = clock(observer_clock)?;
        Some((history, pos, observer_clock, observer_begin))
    };
    let gpu_a = process::snapshot(&cfg.gpu_pids)?;
    let start = clock(libc::CLOCK_MONOTONIC)?;
    let begin = Instant::now();
    let mut previous = cfg.power()?;
    let mut sampled = begin;
    let mut input_joules = 0.0;
    let mut battery_joules = 0.0;
    for second in 1..=cfg.window_seconds {
        let deadline = begin + Duration::from_secs(u64::from(second));
        thread::sleep(deadline.saturating_duration_since(Instant::now()));
        let power = cfg.power()?;
        let now = Instant::now();
        let dt = (now - sampled).as_secs_f64();
        if let (Some(before), Some(after)) = (previous.0, power.0) {
            input_joules += (before + after) * 0.5 * dt;
        }
        battery_joules += (previous.1 + power.1) * 0.5 * dt;
        sampled = now;
        previous = power;
    }
    let end = clock(libc::CLOCK_MONOTONIC)?;
    let gpu_b = process::snapshot(&cfg.gpu_pids)?;
    let (frame_stats, observer_cpu) =
        if let Some((history, pos, observer_clock, observer_begin)) = observation {
            let observer_cpu = clock(observer_clock)? - observer_begin;
            // Allow an in-flight poll to flush; summarize uses monotonic poll time.
            thread::sleep(Duration::from_millis(250));
            let length = history
                .metadata()?
                .len()
                .checked_sub(pos)
                .ok_or("history log truncated")?;
            (
                frames::summarize(BufReader::new(history.take(length)), start, end)?,
                observer_cpu,
            )
        } else {
            (serde_json::Value::Null, 0.0)
        };
    let gpu = process::compare(&gpu_a, &gpu_b)?;
    let wall = end - start;
    let active = clock(libc::CLOCK_PROCESS_CPUTIME_ID)?;
    let cpu_pct = 100.0 * (active + observer_cpu) / wall;
    if cpu_pct >= 0.5 {
        return Err(
            format!("probe CPU {cpu_pct:.4}% including lumen-timing; required <0.5%").into(),
        );
    }
    let power_s = (sampled - begin).as_secs_f64();
    Ok(
        json!({"schema":"lumen-bench/1","requested_s":cfg.window_seconds,"start_mono_s":start,"end_mono_s":end,
        "gpu":gpu,"power":{"samples":u64::from(cfg.window_seconds)+1,"window_s":power_s,"mean_input_w":cfg.measured_charger.as_ref().map(|_| input_joules/power_s),"mean_battery_net_discharge_w":battery_joules/power_s},
        "frames":frame_stats,"collection_scope":if resources_only {"resources"} else {"resources_and_openvr_frames"},"cpu":{"bench_s":active,"observer_s":observer_cpu,"combined_percent_one_core":cpu_pct}}),
    )
}

fn main() -> Result<()> {
    let mut args = std::env::args_os().skip(1);
    let first = args
        .next()
        .ok_or("usage: lumen-bench [--resources-only] CONFIG.json")?;
    let resources_only = first == "--resources-only";
    let cfg = if resources_only {
        args.next()
            .ok_or("resource-only mode requires CONFIG.json")?
    } else {
        first
    };
    if args.next().is_some() {
        return Err("usage: lumen-bench CONFIG.json".into());
    }
    let config = serde_json::from_str(&read(cfg)?)?;
    println!(
        "{}",
        serde_json::to_string_pretty(&capture(config, resources_only)?)?
    );
    Ok(())
}

#[cfg(test)]
mod power_tests {
    use super::*;

    #[test]
    fn battery_measurement_is_independent_of_an_explicit_external_meter() {
        let dir = std::env::temp_dir().join(format!("lumen-power-window-{}", std::process::id()));
        let battery = dir.join("battery");
        let meter = dir.join("input");
        fs::create_dir_all(&battery).unwrap();
        fs::create_dir(&meter).unwrap();
        fs::write(battery.join("type"), "Battery").unwrap();
        fs::write(battery.join("voltage_now"), "4000000").unwrap();
        fs::write(battery.join("current_now"), "-500000").unwrap();
        let mut config = json!({"window_seconds":1,"gpu_pids":[1],"observer_pid":0,
                                "batteries":[battery],"history_log":""});
        assert!(Config::deserialize(&config).is_err());

        config["measured_charger"] = serde_json::Value::Null;
        let battery_only: Config = Config::deserialize(&config).unwrap();
        battery_only.check(true).unwrap();
        assert_eq!(battery_only.power().unwrap(), (None, 2.0));

        config["measured_charger"] = json!(meter);
        let both = Config::deserialize(&config).unwrap();
        fs::write(meter.join("type"), "USB").unwrap();
        fs::write(meter.join("online"), "1").unwrap();
        fs::write(meter.join("voltage_now"), "0").unwrap();
        both.check(true).unwrap();
        assert!(both.power().is_err());
        fs::write(meter.join("voltage_now"), "5000000").unwrap();
        fs::write(meter.join("current_now"), "400000").unwrap();
        assert_eq!(both.power().unwrap(), (Some(2.0), 2.0));
        fs::remove_dir_all(dir).unwrap();
    }
}
