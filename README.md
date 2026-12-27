# Employee Training Monitoring & Analytics

I built this prototype during my internship to help a training team track course completion. It lets you see which courses have the most unfinished assignments, compare teams over time and look up an individual employee’s training history.

## Why this version uses synthetic data

The original project used internal training records. To protect employee privacy and keep company information confidential, I kept the original repository private and replaced the entire dataset with fictional records generated from scratch. The figures you see here describe the demo only.

I kept the Python data preparation workflow, the four-table MySQL model, the FastAPI queries and the Streamlit dashboard. For this version, I replaced company-specific labels, configured a separate local database and adapted the validation checks to the new dataset.

**Try it** — Open Employee Explorer and search for `SYN-E0001`. Then open Data Integrity to see how the app handles different courses that share a course code.

## Explore

- **Overview** shows volume, distinct employees, completion and monthly activity. Filter by course, organization, status and date.
- **Employee Explorer** accepts an identifier such as `SYN-E0001`.
- **Courses** and **Organizations** summarize training activity.
- **Decision Support** highlights courses to review and changes between periods.
- **Analytics Lab** covers reach, repeat activity, time patterns, employee distribution, concentration, course review and comparisons.
- **Data Integrity** checks record consistency and ambiguous course codes. **Incomplete Patterns** explores unfinished training.

## Synthetic data

600 fictional employees, 12 units, 24 courses and 14,400 training records span 2025–2026. Each employee has 24 records. Three course codes are deliberately reused. Two spellings of one title exercise Turkish I/İ normalization. Organization belongs to each training record, not permanently to a person. Status is supplied explicitly. Timestamps are scheduled windows, not evidence of attendance or instruction time.

| Status | Records |
| --- | ---: |
| Tamamlandı (completed) | 12,925 |
| Devam ediyor (ongoing) | 822 |
| Başlamadı (not started) | 653 |

The overall completion rate is 89.76%. These artificial patterns have no operational significance.

## Local setup

Use Python 3.12 and a local MySQL 8.4 server. Start in the project directory. The workbook and prepared CSVs are already included.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
mysql -u root -p < sql/schema.sql
```

Use a new, empty database called `training_synthetic_demo`. The schema does not drop tables. In the MySQL console, use an administrative account to create a dedicated local user. Replace the password placeholder with a unique local password.

```sql
CREATE USER 'training_demo'@'localhost' IDENTIFIED BY '<choose-a-local-password>';
GRANT SELECT, INSERT ON training_synthetic_demo.* TO 'training_demo'@'localhost';
```

Set DB_PASSWORD in the local .env file to match. Keep .env private. The API, loader and tests all use the same demo database. Run the loader once. It refuses to clear populated tables.

```sh
python src/load_mysql.py
python src/validation_tests.py
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

In a second terminal, open the same project folder and run

```sh
source .venv/bin/activate
python src/smoke_test.py
python -m streamlit run src/streamlit_app.py --server.address 127.0.0.1
```

Open http://127.0.0.1:8501 for the dashboard and http://127.0.0.1:8000/docs for the API. Use Ctrl+C in each terminal to stop. On subsequent runs only start the API and dashboard.

## Reproduce the inputs (optional)

```sh
python src/generate_synthetic.py
python src/prepare_data.py
```

These commands regenerate the demo workbook and the prepared files, without updating MySQL. The generator uses a fixed seed and never reads another workbook. Only use synthetic inputs in this project.

## Verification

Tested with Python 3.12, MySQL Community Server 8.4.9, FastAPI 0.141.1, Streamlit 1.69.0 and Altair 5.5.0. The 11 database checks passed. The smoke test requests all 42 GET endpoints and verifies sample KPI and search results. Streamlit AppTest loaded the eight main views and seven Analytics Lab modes against the local API. This is a functional smoke test, not an exhaustive audit of every filter combination.

The synthetic generator, API smoke test and demo packaging were prepared with AI assistance.
