import sqlite3

DB_PATH = "instance/mercado.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# tabela atendimento
cur.execute("""
CREATE TABLE IF NOT EXISTS atendimento (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  family_id INTEGER NOT NULL,
  total_valor INTEGER NOT NULL DEFAULT 0,
  observacao VARCHAR(250),
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(family_id) REFERENCES family(id)
);
""")

# tabela atendimento_item
cur.execute("""
CREATE TABLE IF NOT EXISTS atendimento_item (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  atendimento_id INTEGER NOT NULL,
  product_id INTEGER NOT NULL,
  quantidade INTEGER NOT NULL DEFAULT 1,
  preco_unitario INTEGER NOT NULL DEFAULT 0,
  subtotal INTEGER NOT NULL DEFAULT 0,
  FOREIGN KEY(atendimento_id) REFERENCES atendimento(id),
  FOREIGN KEY(product_id) REFERENCES product(id)
);
""")

print("OK: tabelas atendimento e atendimento_item criadas/confirmadas.")
conn.commit()
conn.close()
