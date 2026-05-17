import sqlite3

# Подключаемся к базе данных (файл polls.db в той же папке)
conn = sqlite3.connect('polls.db')
# Читаем schema.sql
with open('schema.sql', 'r', encoding='utf-8') as f:
    sql_script = f.read()
# Выполняем скрипт (создаёт таблицы poll, option, vote)
conn.executescript(sql_script)
conn.commit()
conn.close()
print("✅ Таблицы успешно созданы!")