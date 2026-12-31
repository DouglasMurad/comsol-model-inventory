# Reading an inventory

Every run requires a fresh output directory. If a run fails partway through, leave that directory aside and choose a new one. The scanner writes summary.json last.

| File | Contents |
| --- | --- |
| all_files.csv | All observed regular files, including supporting files |
| mph_models.csv | Files with an .mph extension, ignoring case |
| same_name_candidates.csv | Models whose filenames repeat across directories, ignoring case |
| matching_hashes.csv | One row per model in a repeated SHA-256 group, sorted by digest |
| pairs.csv | Input path, expected output path and observed state |
| issues.csv | Relative path and reason for each skipped entry or failed check |
| summary.json | Counts, logical model bytes and scan options |

## File columns

Paths use forward slashes and are relative to the source folder. CSV files use UTF-8 with a byte order mark. A leading apostrophe protects spreadsheet cells beginning with =, +, - or @ after whitespace.

The role column gives priority to the _finished.mph suffix. Other MPH files directly inside a folder named blank under the scan root are inputs. Remaining models have role other. Supporting files have role support.

Bytes are logical sizes. modified_utc records the last modification time in UTC. same_name_count includes the file itself for models. An empty sha256 means the file was skipped or hashing failed. Check issues.csv for failures.

## Interpreting results

* **present** means the expected file was observed with a nonzero size.
* **empty** means it contained zero bytes.
* **not_observed** means the scanner did not see that path. Check for access errors and naming differences before scheduling a new run. Path matching follows the host platform's path comparison rules.

When hashing is off, duplicate_groups is null and matching_hashes.csv contains only its header. When enabled, only nonempty models sharing a byte size qualify. Files that change identity, size or modification time during the checks are flagged if detected. A live scan is not an atomic snapshot.

Two paths can refer to the same physical file through hard links. Never infer recoverable disk space from matching hashes alone. Review the file locations and backup policy before manual cleanup.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Reports written without scan issues. Missing or empty outputs can still appear. |
| 1 | Review issues.csv if reports were written. Check terminal errors if the run stopped unexpectedly. |
| 2 | Invalid arguments or a source or destination error. |

The selected root is resolved before scanning. Links and Windows reparse points encountered below it are skipped and logged. Cloud placeholders can be skipped. Use a local copy if needed. Only scan trusted folders.
