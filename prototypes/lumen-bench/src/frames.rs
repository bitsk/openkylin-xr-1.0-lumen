use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::io::BufRead;

#[derive(Deserialize)]
struct Poll {
    poll_mono_s: f64,
    // OpenVR frame index, runtime timestamp, client interval (ms), dropped frames.
    frames: Vec<(u32, f64, f64, u32)>,
}

pub fn summarize(source: impl BufRead, start: f64, end: f64) -> Result<Value> {
    let mut intervals = Vec::new();
    let mut previous_frame: Option<(u32, f64)> = None;
    let mut first_poll = None;
    let mut last_poll = start;
    let mut dropped = 0u64;
    for line in source.lines() {
        let batch: Poll = serde_json::from_str(&line?)?;
        let poll = batch.poll_mono_s;
        if poll > end {
            break;
        }
        if poll < start {
            previous_frame = batch.frames.last().map(|f| (f.0, f.1)).or(previous_frame);
            continue;
        }
        if batch.frames.is_empty() {
            continue;
        }
        if !(0.0..=0.25).contains(&(poll - last_poll)) {
            return Err("gap in OpenVR observer poll coverage".into());
        }
        for (index, time, interval, lost) in batch.frames {
            if interval <= 0.0 {
                return Err(format!("invalid OpenVR interval at frame {index}").into());
            }
            if let Some((prior, seconds)) = previous_frame {
                if index != prior.wrapping_add(1) || time <= seconds {
                    return Err(format!("OpenVR history discontinuity at frame {index}").into());
                }
            }
            intervals.push(interval);
            dropped += u64::from(lost);
            previous_frame = Some((index, time));
        }
        first_poll.get_or_insert(poll);
        last_poll = poll;
    }
    if intervals.is_empty() || end - last_poll > 0.25 {
        return Err("incomplete OpenVR frame coverage".into());
    }
    intervals.sort_unstable_by(f64::total_cmp);
    let quantile = |percent: usize| intervals[(percent * intervals.len()).div_ceil(100) - 1];
    Ok(
        json!({"source":"OpenVR client frame intervals / compositor dropped frames",
        "first_poll_mono_s":first_poll,"last_poll_mono_s":last_poll,
        "count":intervals.len(),"p50_ms":quantile(50),"p95_ms":quantile(95),"p99_ms":quantile(99),
        "runtime_missed_vblanks":dropped}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn quantiles_and_missed_vblanks_use_complete_window_only() {
        let record = |i: u32| {
            format!(
                "{}\n",
                json!({"poll_mono_s":f64::from(i)/100.0,
                "frames":[[i,100.0+f64::from(i),i+1,u32::from(i==99)]]})
            )
        };
        let lines = (0..=101).map(record).collect::<String>();
        let stats = summarize(lines.as_bytes(), 0.01, 1.0).unwrap();
        assert_eq!(stats["p50_ms"], 51.0);
        assert_eq!(stats["p95_ms"], 96.0);
        assert_eq!(stats["p99_ms"], 100.0);
        assert_eq!(stats["runtime_missed_vblanks"], 1);
        assert!(summarize(lines.replace(&record(70), "").as_bytes(), 0.01, 1.0).is_err());
    }
    #[test]
    fn batch_boundary_rejects_skipped_indices_and_stale_coverage() {
        let records = concat!(
            r#"{"poll_mono_s":0.9,"frames":[[40,9,10,0],[41,10,10,0]]}"#,
            "\n",
            r#"{"poll_mono_s":1.1,"frames":[[42,11,9,1],[43,12,12,0]]}"#,
            "\n"
        );
        let sample = summarize(records.as_bytes(), 1.0, 1.2).unwrap();
        assert_eq!(sample["count"], 2);
        assert_eq!(sample["runtime_missed_vblanks"], 1);
        assert!(summarize(records.replace("[42,", "[40,").as_bytes(), 1.0, 1.2).is_err());
        assert!(summarize(records.as_bytes(), 1.0, 1.4).is_err());
    }
}
