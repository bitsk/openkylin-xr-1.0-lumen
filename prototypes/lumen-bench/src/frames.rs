use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::io::BufRead;

#[derive(Deserialize)]
struct Frame {
    schema: u32,
    epoch: u32,
    frame_index: u32,
    missing_indices_before: u32,
    poll_mono_before_seconds: f64,
    runtime_frame_seconds: f64,
    client_interval_ms: f64,
    dropped: u32,
}

/// Attribute history records by the observer's CLOCK_MONOTONIC poll time. Runtime
/// frame seconds are in a different clock domain and are used only for continuity.
pub fn summarize(mut source: impl BufRead, start: f64, end: f64) -> Result<Value> {
    let mut intervals = Vec::new();
    let mut prev: Option<Frame> = None;
    let mut first_poll = None;
    let mut dropped = 0u64;
    let mut line = String::new();
    while source.read_line(&mut line)? > 0 {
        if let Some(data) = line.strip_prefix("MIX_FRAME_TIMING ") {
            let f: Frame = serde_json::from_str(data)?;
            let poll = f.poll_mono_before_seconds;
            if poll > end {
                break;
            }
            if poll >= start {
                if f.schema != 2 || f.missing_indices_before != 0 || f.client_interval_ms <= 0.0 {
                    return Err(
                        format!("incomplete OpenVR history at frame {}", f.frame_index).into(),
                    );
                }
                let prior_poll = match &prev {
                    Some(p)
                        if p.epoch == f.epoch
                            && p.frame_index.wrapping_add(1) == f.frame_index
                            && p.runtime_frame_seconds < f.runtime_frame_seconds =>
                    {
                        p.poll_mono_before_seconds
                    }
                    Some(_) => {
                        return Err(format!(
                            "OpenVR history discontinuity at frame {}",
                            f.frame_index
                        )
                        .into())
                    }
                    None => start,
                };
                if !(0.0..=0.25).contains(&(poll - prior_poll)) {
                    return Err("gap in OpenVR observer poll coverage".into());
                }
                first_poll.get_or_insert(poll);
                dropped += u64::from(f.dropped);
                intervals.push(f.client_interval_ms);
                prev = Some(f);
            }
        } else if let Some(data) = line.strip_prefix("MIX_FRAME_TIMING_STATUS ") {
            #[derive(Deserialize)]
            struct Status {
                poll_mono_seconds: f64,
            }
            let status: Status = serde_json::from_str(data)?;
            if (start..=end).contains(&status.poll_mono_seconds) {
                return Err("OpenVR history unavailable during window".into());
            }
        }
        line.clear();
    }
    let last = prev.ok_or("no OpenVR frames in the observation window")?;
    if end - last.poll_mono_before_seconds > 0.25 {
        return Err("OpenVR history ended before window boundary".into());
    }
    intervals.sort_unstable_by(f64::total_cmp);
    let quantile = |percent: usize| intervals[(percent * intervals.len()).div_ceil(100) - 1];
    Ok(
        json!({"source":"OpenVR client frame intervals / compositor dropped frames",
        "first_poll_mono_s":first_poll,"last_poll_mono_s":last.poll_mono_before_seconds,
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
                "MIX_FRAME_TIMING {}\n",
                json!({"schema":2,"epoch":1,"frame_index":i,
            "missing_indices_before":0,"poll_mono_before_seconds":f64::from(i)/100.0,"runtime_frame_seconds":100.0+f64::from(i),
            "client_interval_ms":i+1,"dropped":u32::from(i==99)})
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
}
