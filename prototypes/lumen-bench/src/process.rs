use crate::{read, Result};
use serde_json::{json, Value};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    os::unix::fs::MetadataExt,
    path::{Path, PathBuf},
    time::Instant,
};

#[derive(Debug)]
pub struct Snapshot {
    at: Instant,
    // Client IDs are unique per DRM device; multiple FDs and processes can share one.
    clients: BTreeMap<(PathBuf, u64), u64>,
    processes: BTreeMap<u32, Process>,
}
#[derive(Debug)]
struct Process {
    start_ticks: u64,
    fd_count: usize,
    dma_fd_count: usize,
    clients: BTreeSet<(PathBuf, u64)>,
    kms_clients: BTreeSet<(String, u64)>,
}
fn engine_ns(value: &str) -> Result<u64> {
    Ok(value
        .strip_suffix(" ns")
        .ok_or("expected drm-engine-gpu unit ns")?
        .parse()?)
}

// The split MSM display controller registers a primary node with its own client IDs.
fn is_display_only(device: &Path, drm_driver: Option<&str>) -> Result<bool> {
    if drm_driver != Some("msm-kms") || !fs::read_link(device.join("driver"))?.ends_with("msm_dpu")
    {
        return Ok(false);
    }
    for entry in fs::read_dir(device.join("drm"))? {
        if entry?
            .file_name()
            .as_encoded_bytes()
            .starts_with(b"renderD")
        {
            return Ok(false);
        }
    }
    Ok(true)
}

fn process_start(dir: &Path) -> Result<u64> {
    let stat = read(dir.join("stat"))?;
    Ok(stat
        .rsplit_once(')')
        .and_then(|(_, fields)| fields.split_whitespace().nth(19))
        .ok_or("missing process starttime")?
        .parse()?)
}

pub fn snapshot(pids: &[u32]) -> Result<Snapshot> {
    let mut clients = BTreeMap::new();
    let mut processes = BTreeMap::new();
    for &pid in pids {
        let dir = PathBuf::from(format!("/proc/{pid}"));
        let start_ticks = process_start(&dir)?;
        let mut p = Process {
            start_ticks,
            fd_count: 0,
            dma_fd_count: 0,
            clients: BTreeSet::new(),
            kms_clients: BTreeSet::new(),
        };
        for entry in
            fs::read_dir(dir.join("fdinfo")).map_err(|e| format!("PID {pid} fdinfo: {e}"))?
        {
            let entry = entry?;
            let path = entry.path();
            // A descriptor may close between readdir and open on this live process.
            let fields = match fs::read_to_string(&path) {
                Ok(fields) => fields,
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => continue,
                Err(e) => return Err(format!("{}: {e}", path.display()).into()),
            };
            p.fd_count += 1;
            let mut id = None;
            let mut driver = None;
            let mut gpu = None;
            for line in fields.lines() {
                if let Some((key, value)) = line.split_once(':') {
                    match key {
                        "exp_name" => p.dma_fd_count += 1,
                        "drm-driver" => driver = Some(value.trim()),
                        "drm-client-id" => id = Some(value.trim().parse::<u64>()?),
                        "drm-engine-gpu" => {
                            gpu = Some(engine_ns(value.trim()).map_err(|e| {
                                format!("PID {pid} fd {:?}: {e}", entry.file_name())
                            })?)
                        }
                        _ => (),
                    }
                }
            }
            if let Some(id) = id {
                let node = dir.join("fd").join(entry.file_name());
                let dev = match fs::metadata(&node) {
                    Ok(meta) => meta.rdev(),
                    Err(e) if e.kind() == std::io::ErrorKind::NotFound => continue,
                    Err(e) => return Err(format!("{}: {e}", node.display()).into()),
                };
                let device = Path::new("/sys/dev/char")
                    .join(format!("{}:{}", libc::major(dev), libc::minor(dev)))
                    .join("device")
                    .canonicalize()?;
                let ns = match gpu {
                    Some(ns) => ns,
                    None if is_display_only(&device, driver)? => {
                        let name = device
                            .file_name()
                            .and_then(|s| s.to_str())
                            .ok_or("invalid KMS sysfs device name")?;
                        p.kms_clients.insert((name.to_owned(), id));
                        continue;
                    }
                    None => {
                        return Err(format!(
                            "PID {pid} DRM client {id} on {} lacks drm-engine-gpu",
                            device.display()
                        )
                        .into())
                    }
                };
                let key = (device, id);
                p.clients.insert((key.0.to_owned(), id));
                clients.entry(key).or_insert(ns);
            }
        }
        if process_start(&dir)? != start_ticks {
            return Err(format!("PID {pid} changed during descriptor enumeration").into());
        }
        if p.clients.is_empty() {
            return Err(format!("PID {pid} has no DRM GPU client").into());
        }
        if processes.insert(pid, p).is_some() {
            return Err(format!("duplicate GPU process {pid}").into());
        }
    }
    Ok(Snapshot {
        at: Instant::now(),
        clients,
        processes,
    })
}

pub fn compare(a: &Snapshot, b: &Snapshot) -> Result<Value> {
    if a.clients.keys().ne(b.clients.keys()) {
        return Err("DRM clients changed during the window".into());
    }
    let seconds = (b.at - a.at).as_secs_f64();
    let mut clients = Vec::new();
    for (key, ns) in &a.clients {
        let end = b.clients[key];
        let delta = end
            .checked_sub(*ns)
            .ok_or_else(|| format!("client {} GPU counter reset", key.1))?;
        let owners: Vec<_> = a
            .processes
            .iter()
            .filter(|(_, p)| p.clients.contains(key))
            .map(|(pid, _)| pid)
            .collect();
        let device = key
            .0
            .file_name()
            .and_then(|s| s.to_str())
            .ok_or("invalid DRM sysfs device name")?;
        clients.push(json!({"device":device,"client_id":key.1,"pids":owners,
            "start_ns":ns,"end_ns":end,"gpu_ms_per_s":delta as f64/1e6/seconds}));
    }
    let mut processes = Vec::new();
    for (pid, p) in &a.processes {
        let end = &b.processes[pid];
        if p.start_ticks != end.start_ticks
            || p.clients != end.clients
            || p.kms_clients != end.kms_clients
        {
            return Err(format!("PID {pid} or its DRM ownership changed").into());
        }
        processes.push(
            json!({"pid":pid,"fd_start":p.fd_count,"fd_end":end.fd_count,
            "dmabuf_fd_start":p.dma_fd_count,"dmabuf_fd_end":end.dma_fd_count, "display_only_clients":p.kms_clients}),
        );
    }
    Ok(json!({"window_s":seconds,"clients":clients,"processes":processes}))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;
    #[test]
    fn split_display_node_does_not_hide_a_missing_render_counter() {
        use std::os::unix::fs::symlink;
        let device =
            std::env::temp_dir().join(format!("lumen-drm-topology-{}", std::process::id()));
        fs::create_dir(&device).unwrap();
        let drm = device.join("drm");
        fs::create_dir(&drm).unwrap();
        fs::create_dir(drm.join("card1")).unwrap();
        fs::create_dir(drm.join("controlD65")).unwrap();
        symlink("msm_dpu", device.join("driver")).unwrap();
        assert!(is_display_only(&device, Some("msm-kms")).unwrap());
        assert!(!is_display_only(&device, Some("msm")).unwrap());
        fs::create_dir(drm.join("renderD128")).unwrap();
        assert!(!is_display_only(&device, Some("msm-kms")).unwrap());
        fs::remove_dir_all(device).unwrap();
    }

    #[test]
    fn shared_client_is_counted_once_and_resets_reject_window() {
        let start = Instant::now();
        let snap = |at, ns| {
            let key = (PathBuf::from("gpu"), 3);
            let processes = [31, 32]
                .map(|pid| {
                    (
                        pid,
                        Process {
                            start_ticks: 1,
                            fd_count: 3,
                            dma_fd_count: 1,
                            clients: [key.clone()].into(),
                            kms_clients: BTreeSet::new(),
                        },
                    )
                })
                .into();
            Snapshot {
                at,
                processes,
                clients: [(key, ns)].into(),
            }
        };
        let a = snap(start, 1_000_000);
        let b = snap(start + Duration::from_secs(2), 5_000_000);
        let stats = compare(&a, &b).unwrap();
        assert_eq!(stats["clients"].as_array().unwrap().len(), 1);
        assert_eq!(stats["clients"][0]["gpu_ms_per_s"], 2.0);
        assert_eq!(stats["clients"][0]["pids"], json!([31, 32]));
        assert!(compare(&b, &snap(b.at + Duration::from_secs(1), 0)).is_err());
    }
}
