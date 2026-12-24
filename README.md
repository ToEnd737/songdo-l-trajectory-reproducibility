# Songdo L trajectory prediction: data splits and preprocessing

This companion repository documents the Songdo evaluation protocol for GRCF-MPGF-Mamba. It contains the exact recording assignments, per-drone window counts, and preprocessing settings. It does not redistribute the source trajectories, imagery, video, caches, or model checkpoints, and it is not a standalone model repository.

## Obtain the source data

Download `2022-10-04_L.zip` and `2022-10-07_L.zip` from the [official Songdo Traffic data record on Zenodo (v1)](https://doi.org/10.5281/zenodo.13828384). The original dataset is attributed to its authors and distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); please also cite the [dataset paper](https://doi.org/10.1016/j.trc.2025.105205). Use the SHA-256 and byte size of each extracted CSV in [`songdo_L_splits.csv`](songdo_L_splits.csv) to check that the files match the archived experiment inputs. The checksums describe the original CSV bytes, not the ZIP files. Do not re-save the CSVs in a spreadsheet application or normalize their line endings.

Place the two extracted directories in `trajectories/` under a separate dataset root, not in this repository:

```text
songdo/
  trajectories/
    2022-10-04_L/2022-10-04_L_AM1.csv   (and the other files for this date)
    2022-10-07_L/2022-10-07_L_PM5.csv   (and the other files for this date)
```

Validate the split list and the extracted files with Python (standard library only):

```sh
python verify_inputs.py --trajectory-root /path/to/songdo/trajectories
```

## Fixed split

Each complete recording CSV is assigned to one split. Drone IDs 6 and 7 are processed separately, producing one shard per recording and drone. Windows are not shuffled across splits, and trajectory, neighbor and regional-flow processing never mixes recordings or drones. The split is fixed by the manifest, not by a training seed.

| Split | Recordings | Shards | Trajectory windows |
|---|---:|---:|---:|
| Train | 17 | 34 | 903,921 |
| Validation | 2 | 4 | 116,261 |
| Test | 1 | 2 | 86,258 |
| Total | 20 | 40 | 1,106,440 |

Validation holds out `2022-10-04_L_PM5.csv` and `2022-10-07_L_AM5.csv`. Test holds out `2022-10-07_L_PM5.csv` in the nested `2022-10-07_L/` directory. No separate PM5 copy or single-recording development split is used. `manifest_index` is the original source-file ID; preserve the row order and ID values. `row_count` is the number of CSV data rows before drone filtering and windowing. `windows_drone_6` and `windows_drone_7` are the post-preprocessing counts from the formal shard manifests.

## Preprocessing

1. Use `Local_Time` and `Ortho_X/Ortho_Y`. Within each recording, drone, and vehicle track, sort by time and keep the first occurrence of duplicate timestamps. Split at gaps greater than 0.5 s and linearly resample each remaining track segment to 5 Hz.
2. Use 15 observed steps and 25 future steps, with a stride of 5 samples (1 s). Require the entire window to fit within one segment. Translate positions by the last observed target position without rotating axes. The two displacement features are successive position differences in Ortho pixels per step, with zero displacement in the first history row.
3. Build one 12 × 12 flow grid for each of the 15 observed ticks, using a fixed 60 m × 60 m region around the final observed target position. Count other agents from the same recording, drone, and tick. The six channels are vehicle count, occupancy, mean relative x/y displacement per step, mean speed magnitude, and speed standard deviation. Empty cells remain zero. The archived Flow-v1 grid uses `0.03018875` m/Ortho pixel for its extent; archived formal evaluation uses `0.03013218554027127` m/Ortho pixel for reporting ADE/FDE in meters.
4. Fit trajectory and flow normalization on training shards only. Log-transform vehicle count with `log1p` before standardization, retain binary occupancy, and standardize the four velocity/speed channels using occupied cells at valid ticks. Archived GRCF scaling statistics also use training data only: 100,000 windows sampled uniformly without replacement (sampling seed 42).

[`songdo_L_preprocessing.yaml`](songdo_L_preprocessing.yaml) is compatible with the original project's manifest-driven builder. If you have the project code and its dependencies, run the following **from the project root**, replacing the paths with your own. Use a fresh output directory for a new build; this command generates the full cache and requires substantial disk space. The companion files alone provide the split and preprocessing specification, not the full model implementation.

```sh
python -m scripts.prepare_server_data \
  --config /path/to/companion/songdo_L_preprocessing.yaml \
  --mode multi_file \
  --manifest /path/to/companion/songdo_L_splits.csv \
  --data-root /path/to/songdo \
  --output-root /path/to/new-songdo-cache \
  --drone-ids 6 7
```

For GRCF, the original project generates the train-only scaling separately:

```sh
python -m scripts.compute_grey_relation_statistics \
  --train-shard-manifest /path/to/new-songdo-cache/train_shards.json \
  --output /path/to/new-songdo-cache/train_grey_relation_statistics.json \
  --max-samples 100000 --seed 42
```
