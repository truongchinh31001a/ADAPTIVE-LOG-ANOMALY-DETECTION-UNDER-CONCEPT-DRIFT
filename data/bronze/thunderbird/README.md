# Thunderbird source data

Official LogPAI Loghub v8: https://zenodo.org/records/8196385

Source description: https://github.com/logpai/loghub/blob/master/Thunderbird/README.md

Download `Thunderbird.tar.gz` from the versioned source above. Published MD5:
`0891b048df2919dc78c99c4428686b44`. The pilot verifies the complete archive and
extracts only the first 2,000,000 lines of `Thunderbird.log`; it never unpacks the
31.8 GB member in full. Raw data is excluded from Git.

## License notice (Loghub)

The datasets are freely available for research or academic work, subject to the
following condition: For any usage or distribution of the loghub datasets, please
refer to the loghub repository URL (https://github.com/logpai/loghub) and cite the
loghub paper (Loghub: A Large Collection of System Log Datasets for AI-driven Log
Analytics) where applicable. The above license notice shall be included in all
copies of the datasets.

## Citations

- Adam J. Oliner and Jon Stearley. What Supercomputers Say: A Study of Five System
  Logs. DSN 2007.
- Jieming Zhu et al. Loghub: A Large Collection of System Log Datasets for AI-driven
  Log Analytics. ISSRE 2023.

## Reproduction

```powershell
.venv\Scripts\python.exe scripts/prepare_thunderbird.py --archive data/bronze/thunderbird/Thunderbird.tar.gz
.venv\Scripts\python.exe scripts/run_thunderbird.py --seed 1101
.venv\Scripts\python.exe scripts/run_thunderbird.py --seed 1202
.venv\Scripts\python.exe scripts/run_thunderbird.py --seed 1303
.venv\Scripts\python.exe scripts/build_thunderbird_analysis.py
```

The execution deliberately refuses to overwrite an existing seed directory. Preserve
old attempts and version the config/output for a new experiment.
