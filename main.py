from google.cloud import bigquery, storage
from collections import defaultdict
from datetime import datetime

# === CONFIG ===
PROJECT_ID = "itse-a"
DATASET_ID = "big3s_cleanup"
BUCKET_NAME = "big3s"
OUTPUT_FILE = "erm_schema.dbml"  # Name der Datei im Bucket

client = bigquery.Client(project=PROJECT_ID)
storage_client = storage.Client(project=PROJECT_ID)

print("🔍 Lese Tabellen und Spalten aus BigQuery...")

# === SQL: Hole Schema aus INFORMATION_SCHEMA ===
query = f"""
SELECT
  table_name,
  column_name,
  data_type,
  ordinal_position
FROM
  `{PROJECT_ID}.{DATASET_ID}.INFORMATION_SCHEMA.COLUMNS`
ORDER BY
  table_name, ordinal_position
"""
df = client.query(query).to_dataframe()
print(f"✅ {len(df)} Spalten gefunden in {df['table_name'].nunique()} Tabellen")

# === 1️⃣ Baue Tabellenstruktur ===
tables = defaultdict(list)
for _, row in df.iterrows():
    tables[row["table_name"]].append((row["column_name"], row["data_type"]))

# === 2️⃣ Finde potenzielle Joins ===
join_counts = df.groupby("column_name")["table_name"].apply(list).reset_index()
join_candidates = join_counts[join_counts["table_name"].apply(lambda x: len(x) > 1)]

# === 3️⃣ Baue DBML ===
dbml = []

# Header mit Metadaten
dbml.append(f"// ERM Schema für {DATASET_ID}")
dbml.append(f"// Generiert: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
dbml.append(f"// Tabellen: {len(tables)} | Spalten: {len(df)} | Beziehungen: {len(join_candidates)}\n")

# Tabellen
for table, cols in tables.items():
    dbml.append(f"Table {table} {{")
    for col, dtype in cols:
        dbml.append(f"  {col} {dtype}")
    dbml.append("}\n")

# Beziehungen
dbml.append("// Beziehungen (automatisch erkannt)\n")
for _, row in join_candidates.iterrows():
    col = row["column_name"]
    tables_list = row["table_name"]
    for i in range(len(tables_list) - 1):
        left = tables_list[i]
        right = tables_list[i + 1]
        dbml.append(f"Ref: {right}.{col} > {left}.{col}")

dbml_content = "\n".join(dbml)

# === 4️⃣ Speichere in Cloud Storage ===
bucket = storage_client.bucket(BUCKET_NAME)
blob = bucket.blob(OUTPUT_FILE)
blob.upload_from_string(dbml_content, content_type='text/plain')

print(f"\n✅ ERM-Schema gespeichert in: gs://{BUCKET_NAME}/{OUTPUT_FILE}")
print(f"📊 {len(tables)} Tabellen, {len(df)} Spalten, {len(join_candidates)} Beziehungen")
print(f"\n🔗 Download-Link:")
print(f"https://console.cloud.google.com/storage/browser/_details/{BUCKET_NAME}/{OUTPUT_FILE}?project={PROJECT_ID}")
print("\n👉 Öffne https://dbdiagram.io, klicke auf 'Import > DBML' und lade die Datei hoch")
print(f"\n📥 Erste 500 Zeichen:")
print(dbml_content[:500] + "..." if len(dbml_content) > 500 else dbml_content)