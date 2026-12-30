import sqlite3
import pandas as pd

#-----------Load Method----------------

df = pd.read_csv("data/SampleData1.csv")

#--------Transform method---------------

# 1. We check if there are exact duplicate rows (the first one stays, the repeated one is True)
err_duplicado = df.duplicated(keep="first")

# 2. We try to convert Timestamp to actual date. Anything that is not a date ("invalid_timestamp") becomes null.
fechas = pd.to_datetime(df["Timestamp"], errors="coerce")
err_fecha = fechas.isna()

# 3. We check the rest of the columns (isna() means "is it empty?")
err_maquina  = df["Machine ID"].isna()
err_producto = df["Product ID"].isna()
err_ciclo    = df["Cycle Time"].isna() | (df["Cycle Time"] < 0)
err_defectos = df["Defect Count"].isna() | (df["Defect Count"] < 0)
err_temp     = df["Temperature"].isna()
err_estado   = ~df["Production Status"].isin(["Completed", "Rejected", "Downtime"]) #Not in the array if results

#----CONDITIONS--------
# A row has an error if it fails in ANY of the rules
tiene_error = (
    err_fecha | err_maquina | err_producto | err_ciclo |
    err_defectos | err_temp | err_estado | err_duplicado
)

# We create two separate tables
df_errores = df[tiene_error].copy()    # Only bad rows
df_limpio  = df[~tiene_error].copy()   # Good one rows (the ~ means "NO error")

# Agregamos tu columna de alerta de temperatura en la tabla limpia (True si pasa de 100 o baja de 0)
df_limpio["temp_alert"] = (df_limpio["Temperature"] > 100) | (df_limpio["Temperature"] < 0)

#-----Load (Save in SQL)-------

# Open or create the production.db database file
conn = sqlite3.connect("production.db")

# Save both tables in SQLite (if_exists="replace" avoid duplicating if you run it twice)
df_limpio.to_sql("production_records", conn, if_exists="replace", index=False)
df_errores.to_sql("error_records", conn, if_exists="replace", index=False)

conn.close()

#------Calculate and show metricsa-------
total_registros = len(df)
promedio_ciclo  = df_limpio["Cycle Time"].mean()
total_defectos  = int(df_limpio["Defect Count"].sum())
conteo_maquinas = df_limpio["Machine ID"].value_counts().sort_index()
porcentaje_err  = (len(df_errores) / total_registros) * 100

print(f"1. Total input records:       {total_registros}")
print(f"2. Average cycle time:        {promedio_ciclo:.2f}")
print(f"3. Total defects:             {total_defectos}")
print(f"5. Error percentage:          {porcentaje_err:.2f}% ({len(df_errores)} errores)")
print(f"   Temperature alerts (kept): {df_limpio['temp_alert'].sum()}")
print("\n4. Production count by machine:")
print(conteo_maquinas)