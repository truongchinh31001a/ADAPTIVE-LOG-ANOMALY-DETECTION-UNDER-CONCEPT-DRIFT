# HDFS_v1 source data

Source: https://zenodo.org/records/8196385 (LogPAI Loghub v8).
Source description: https://github.com/logpai/loghub/blob/master/HDFS/README.md

Archive `HDFS_v1.zip`, published MD5 `76a24b4d9a6164d543fb275f89773260`.
The preparation script verifies the full archive and extracts `HDFS.log`,
`preprocessed/anomaly_label.csv` and the source README. Keep raw files outside Git.
Labels belong to block traces, not individual messages.

## License notice (Loghub)

The datasets are freely available for research or academic work, subject to the
following condition: For any usage or distribution of the loghub datasets, please
refer to the loghub repository URL (https://github.com/logpai/loghub) and cite the
loghub paper (Loghub: A Large Collection of System Log Datasets for AI-driven Log
Analytics) where applicable. The above license notice shall be included in all
copies of the datasets.

## Citations

- Wei Xu et al. Detecting Large-Scale System Problems by Mining Console Logs.
  SOSP 2009.
- Jieming Zhu et al. Loghub: A Large Collection of System Log Datasets for AI-driven
  Log Analytics. ISSRE 2023.

## Reproduction in a fresh checkout

Download the archive to this directory. Use the locked Python environment:

```powershell
.venv\Scripts\python.exe scripts/prepare_hdfs.py
.venv\Scripts\python.exe scripts/run_hdfs_baseline.py --seed 1101
.venv\Scripts\python.exe scripts/run_hdfs_baseline.py --seed 1202
.venv\Scripts\python.exe scripts/run_hdfs_baseline.py --seed 1303
.venv\Scripts\python.exe scripts/build_hdfs_analysis.py
```

Preparation and runs deliberately refuse to overwrite existing attempts. Preserve
existing evidence when creating a separately versioned experiment. Baseline V1 has
static DeepLog block predictions; no adaptive-policy results are implied.
