from flask import Flask, render_template, request, redirect, url_for, flash, abort
import sqlite3
import click
from flask import g

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-key'
app.config['DATABASE'] = 'polls.db'

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(
            app.config['DATABASE'],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
    return g.db

def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    with app.open_resource('schema.sql') as f:
        db.executescript(f.read().decode('utf8'))

@app.cli.command('init-db')
def init_db_command():
    init_db()
    click.echo('База данных инициализирована.')

@app.teardown_appcontext
def teardown_db(exception=None):
    close_db()

# ---- Маршруты ----
def get_poll(poll_id):
    db = get_db()
    poll = db.execute('SELECT * FROM poll WHERE id = ?', (poll_id,)).fetchone()
    if poll is None:
        abort(404)
    return poll

def get_options(poll_id):
    db = get_db()
    return db.execute('SELECT * FROM option WHERE poll_id = ? ORDER BY id', (poll_id,)).fetchall()

def has_voted(poll_id, ip):
    db = get_db()
    return db.execute('SELECT 1 FROM vote WHERE poll_id = ? AND ip_address = ?', (poll_id, ip)).fetchone() is not None

def register_vote(poll_id, option_id, ip):
    db = get_db()
    db.execute('UPDATE option SET votes = votes + 1 WHERE id = ?', (option_id,))
    db.execute('INSERT INTO vote (poll_id, ip_address) VALUES (?, ?)', (poll_id, ip))
    db.commit()

@app.route('/')
def index():
    db = get_db()
    polls = db.execute('SELECT id, question, created FROM poll ORDER BY created DESC').fetchall()
    return render_template('index.html', polls=polls)

@app.route('/create', methods=('GET', 'POST'))
def create_poll():
    if request.method == 'POST':
        question = request.form.get('question', '').strip()
        options = [request.form.get(f'option_{i}', '').strip() for i in range(1, 6) if request.form.get(f'option_{i}')]
        options = [opt for opt in options if opt]
        error = None
        if not question:
            error = 'Вопрос обязателен.'
        elif len(options) < 2:
            error = 'Нужно минимум 2 варианта.'
        elif len(options) > 5:
            error = 'Максимум 5 вариантов.'
        if error:
            flash(error)
        else:
            db = get_db()
            cur = db.execute('INSERT INTO poll (question) VALUES (?)', (question,))
            poll_id = cur.lastrowid
            for opt_text in options:
                db.execute('INSERT INTO option (poll_id, text) VALUES (?, ?)', (poll_id, opt_text))
            db.commit()
            flash('Опрос создан!')
            return redirect(url_for('index'))
    return render_template('create_poll.html')

@app.route('/poll/<int:poll_id>', methods=('GET', 'POST'))
def poll(poll_id):
    poll = get_poll(poll_id)
    options = get_options(poll_id)
    client_ip = request.remote_addr
    if request.method == 'POST':
        option_id = request.form.get('option')
        if not option_id:
            flash('Выберите вариант.')
        elif has_voted(poll_id, client_ip):
            flash('Вы уже голосовали.')
        else:
            option = get_db().execute('SELECT * FROM option WHERE id = ? AND poll_id = ?', (option_id, poll_id)).fetchone()
            if option:
                register_vote(poll_id, option_id, client_ip)
                flash('Голос учтён!')
                return redirect(url_for('results', poll_id=poll_id))
            else:
                flash('Некорректный вариант.')
        return redirect(url_for('poll', poll_id=poll_id))
    voted = has_voted(poll_id, client_ip)
    return render_template('poll.html', poll=poll, options=options, voted=voted)

@app.route('/results/<int:poll_id>')
def results(poll_id):
    poll = get_poll(poll_id)
    options = get_options(poll_id)
    total = sum(o['votes'] for o in options)
    opts = [{'text': o['text'], 'votes': o['votes'], 'percent': round(o['votes']/total*100, 1) if total>0 else 0} for o in options]
    return render_template('results.html', poll=poll, options=opts, total_votes=total)

@app.route('/delete/<int:poll_id>', methods=('POST',))
def delete_poll(poll_id):
    poll = get_poll(poll_id)
    get_db().execute('DELETE FROM poll WHERE id = ?', (poll_id,))
    get_db().commit()
    flash(f'Опрос "{poll["question"]}" удалён.')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)