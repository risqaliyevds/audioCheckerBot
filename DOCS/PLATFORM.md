Yes, this is fully feasible. Below is a **clean, correct, and comprehensive prompt** you can give to your Python-based AI agent (or autonomous coding agent) to design and implement the Telegram Analyzer Bot exactly as you described.

---

## Comprehensive Prompt for AI Agent (Python)

### Role and Objective

You are a senior Python engineer and audio signal processing specialist.
Your task is to design and implement a **Telegram Bot** that analyzes a dataset of audio files stored in **Google Drive folders** and produces **dataset-level statistics** and **per-audio detailed metadata**.

The bot must be production-oriented, modular, readable, and well-documented.

---

## Functional Requirements

### 1. Input Interface (Telegram Bot)

* The system must be implemented as a **Telegram Bot**.
* The bot should accept:

  * A **Google Drive folder path** or **folder ID** as input.
* The bot must:

  * Access the folder
  * Recursively scan all audio files inside it
  * Ignore non-audio files gracefully

---

### 2. Supported Audio Formats

* At minimum:

  * WAV
  * MP3
  * FLAC
  * OGG
* The system should be extensible to support more formats later.

---

### 3. Audio Validation & Analysis Rules

Each audio file must be analyzed independently according to the following rules:

#### 3.1 Silence Detection

* Detect silent segments using RMS / energy-based analysis.
* If **more than 20%** of the total duration is silence → mark audio as **invalid**.
* Silence threshold should be configurable (e.g., -40 dB).

#### 3.2 Sample Rate Validation

* Extract the sample rate.
* Classification:

  * `< 8 kHz` → **Invalid (telephone-quality audio)**
  * `8 kHz`
  * `16 kHz`
  * `> 16 kHz`
* Count statistics per category.

#### 3.3 Channel Detection

* Detect channel configuration:

  * Mono
  * Stereo
* Track dataset-level counts.

#### 3.4 Noise / Artifact Trimming (Leading Section)

* Detect and trim:

  * Initial non-speech noise
  * Robotic TTS artifacts
  * Signal spikes
  * Beeps / “goodok” tones
* Only trim **leading** non-speech audio.
* Do NOT aggressively trim internal pauses.

#### 3.5 Speech Detection (Approximate)

* Detect speech regions using:

  * Simple Voice Activity Detection (VAD)
  * OR energy + zero-crossing heuristics
* Precision does NOT need to be perfect, but must be **close to real speech duration**.
* Compute:

  * Total duration
  * Speech-only duration
  * Silence duration

---

### 4. Audio Validity Rules

An audio is **invalid** if ANY of the following is true:

* More than 20% silence
* Sample rate < 8 kHz
* No detectable speech
* Corrupted or unreadable file

---

## Dataset-Level Statistics (Required Output)

Compute and report:

* Total number of audio files
* Number of audios with >20% silence
* Number of audios by sample rate:

  * 8 kHz
  * 16 kHz
  * > 16 kHz
* Number of mono audios
* Number of stereo audios
* Number of invalid audios
* Total audio duration (sum)
* Total speech duration (sum)
* Speech-to-total ratio for the dataset

---

## Per-Audio Metadata (Required)

For **each audio file**, store:

* File name
* Relative path
* Duration (seconds)
* Speech duration (seconds)
* Silence duration (seconds)
* Silence percentage
* Sample rate
* Channels (mono/stereo)
* Valid / Invalid
* Invalid reason(s)

---

## Output Formats

### 1. XML File (Mandatory)

* One XML file containing **per-audio detailed metadata**.
* Each `<audio>` node must represent one file.
* Structured, readable, and schema-friendly.

### 2. Excel File (Mandatory)

* One `.xlsx` file with:

  * Sheet 1: Per-audio metadata table
  * Sheet 2: Dataset-level summary statistics

---

## Telegram Bot Response Behavior

* After analysis completes:

  * Send a short **summary message** in Telegram
  * Attach:

    * XML file
    * Excel file
* If errors occur:

  * Return meaningful Telegram error messages

---

## Technical Constraints & Guidelines

### Language & Libraries

* Python 3.10+
* Recommended libraries:

  * `librosa`
  * `soundfile`
  * `webrtcvad` (optional)
  * `pydub`
  * `numpy`
  * `pandas`
  * `openpyxl`
  * `lxml` or `xml.etree.ElementTree`
  * `python-telegram-bot`
  * Google Drive API

### Architecture

* Modular structure:

  * `bot/`
  * `audio_analysis/`
  * `vad/`
  * `exporters/`
  * `utils/`
* Clear separation of concerns.
* Configurable thresholds (silence %, dB, min speech duration).

---

## Code Quality Requirements

* Clean, readable, commented code
* Type hints where appropriate
* Robust error handling
* Logging for processing steps
* No hard-coded paths or credentials

---

## Final Goal

The final system must allow a user to:

1. Send a Google Drive folder path via Telegram
2. Receive:

   * High-level dataset statistics
   * XML with per-audio analysis
   * Excel with both summary and details
3. Use the results to evaluate **audio dataset quality and performance**

---

If you want, I can next:

* Design the **folder structure**
* Provide a **reference architecture diagram**
* Write a **starter code template**
* Recommend **exact silence & VAD parameters**
* Or convert this into a **system prompt for an autonomous coding agent**

Just tell me which step you want next.

Below is a **clear, engineering-level answer** focused on **system sizing, performance expectations, and progress reporting**, written from a production perspective.

---

# System Requirements for Audio Analyzer Telegram Bot

The workload you described (≈ 50–100 hours of audio per run, up to ~200 files) is **CPU-bound**, moderately **I/O-heavy**, and **memory-light**. GPU acceleration is **not required**.

---

## 1. Performance Characteristics (What Actually Costs Time)

### CPU

Most of the processing time is spent on:

* Audio decoding (MP3 / WAV / FLAC)
* Silence detection (frame-level RMS)
* VAD / speech detection
* Channel and sample rate inspection

These are:

* **Sequential, numeric operations**
* Poor GPU candidates
* Scale almost linearly with **audio duration**

### RAM

* Audio is processed **file-by-file**
* You should **never load the entire dataset into memory**
* RAM usage stays relatively stable

### Disk I/O

* Reading compressed audio from disk or Google Drive
* Writing small XML / Excel outputs
* I/O is not the bottleneck if local SSD is used

---

## 2. Baseline System Requirements (Minimum Viable)

This configuration is acceptable but slow for large datasets.

| Component | Minimum               |
| --------- | --------------------- |
| CPU       | 4 vCPUs               |
| RAM       | 8 GB                  |
| Storage   | 50+ GB SSD            |
| OS        | Linux (Ubuntu 20.04+) |
| Python    | 3.10+                 |

**Expected performance**

* ~1× real-time processing
* 50 hours audio → 45–60 minutes
* Progress updates feel slow but acceptable

Use this **only for testing or small datasets**.

---

## 3. Recommended Production Configuration (Balanced)

This is the **sweet spot** for your use case.

| Component | Recommended                  |
| --------- | ---------------------------- |
| CPU       | 8 vCPUs (modern x86)         |
| RAM       | 16 GB                        |
| Storage   | 100–200 GB NVMe SSD          |
| OS        | Ubuntu 22.04 LTS             |
| Network   | Stable (for Drive downloads) |

**Expected performance**

* ~2.5–3× real-time
* 50 hours audio → 15–20 minutes
* 100 hours audio → 30–40 minutes
* Telegram progress feels responsive

This is **strongly recommended**.

---

## 4. High-Performance Configuration (Optional)

Only required if:

* You run **multiple analyses concurrently**
* You plan to scale this as a service

| Component    | High-End                  |
| ------------ | ------------------------- |
| CPU          | 16 vCPUs                  |
| RAM          | 32 GB                     |
| Storage      | NVMe SSD                  |
| Queue system | Optional (Redis / Celery) |

**Expected performance**

* ~4–6× real-time
* 100 hours audio → ~15–20 minutes

---

## 5. Parallelism Strategy (Critical)

### Correct Approach

* Process **multiple files in parallel**
* Do NOT parallelize inside one audio file

Recommended:

* `multiprocessing.Pool`
* Workers = `CPU cores − 1`

Example:

* 8 cores → 6–7 workers
* Each worker processes one audio file at a time

This gives **near-linear speedup**.

---

## 6. Memory Usage Estimation

Approximate per-worker memory:

* Audio buffer: 10–50 MB
* librosa overhead: ~50 MB
* Python process overhead: ~40 MB

Total per worker ≈ **150 MB**

Example:

* 8 workers → ~1.2 GB
* Safe RAM buffer → 16 GB is plenty

---

## 7. Progress Bar in Telegram (Yes, It Is Possible)

Telegram does not support native progress bars, but you can **simulate progress**.

### Strategy

* Track:

  * Total audio duration (sum of files)
  * Processed duration so far
* Update Telegram message periodically

### Example UX

```
Analyzing dataset...

Progress: ███████░░░░░░ 63%
Processed: 31.5 / 50.0 hours
Files: 124 / 200
ETA: ~7 minutes
```

### Technical Implementation

* Edit the same message using `edit_message_text`
* Update every:

  * N files
  * or every 10–15 seconds
* Avoid excessive updates (Telegram rate limits)

---

## 8. Time Estimation Formula (Useful for ETA)

```
processing_time ≈ audio_duration / speed_factor
```

Where:

* speed_factor:

  * 1.0 → 4 cores
  * 2.5 → 8 cores
  * 4.0 → 16 cores

Example:

* 50 hours audio
* 8 cores

```
50 / 2.5 ≈ 20 minutes
```

---

## 9. Google Drive Considerations

If audio is in Google Drive:

* Download first to local SSD
* Cache locally
* Avoid streaming analysis

Recommendation:

* One-time download
* Reuse cached files
* Hash files to avoid re-processing

---

## 10. Summary Recommendation (Clear Answer)

### Best Practical Choice

* **8 vCPU**
* **16 GB RAM**
* **NVMe SSD**
* **Ubuntu**
* **Multiprocessing**
* **Telegram progress updates**

This configuration:

* Handles 100+ hours safely
* Provides good UX
* Is cost-effective
* Scales later if needed

---

## Next Steps (Optional)

If you want, I can:

1. Design **progress-tracking architecture**
2. Provide **Telegram progress bar code**
3. Calculate **exact ETA logic**
4. Suggest **cloud providers & instance types**
5. Provide **Docker resource limits**

Tell me which one you want next.
