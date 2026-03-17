import sqlite3

DB_PATH = "instance/mercado.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

try:
    cur.execute("ALTER TABLE product ADD COLUMN preco REAL DEFAULT 0;")
    print("OK: coluna preco adicionada em product.")
except Exception as e:
    print("Aviso: nao consegui adicionar preco (talvez ja exista).")
    print("Detalhe:", e)

conn.commit()
conn.close()
print("Concluido.")
