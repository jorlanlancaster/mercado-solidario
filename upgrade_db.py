import sqlite3

DB_PATH = "instance/mercado.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

try:
    cur.execute("ALTER TABLE family ADD COLUMN saldo_creditos INTEGER DEFAULT 0;")
    print("OK: coluna saldo_creditos adicionada em family.")
except Exception as e:
    print("Aviso: nao consegui adicionar saldo_creditos (talvez ja exista).")
    print("Detalhe:", e)

conn.commit()
conn.close()
print("Concluido.")
