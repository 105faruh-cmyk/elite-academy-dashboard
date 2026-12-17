"""Дашборд РОПа: читает amoCRM по токену (только GET) и пишет зашифрованный rop.enc.json.
Переменные: AMO_TOKEN, ROP_PASSWORD (секреты GitHub), AMO_DOMAIN, OUT."""
import base64, collections, concurrent.futures as cf, datetime as dt, hashlib, json, os, sys, threading, time, urllib.error, urllib.parse, urllib.request

PIPE = 9612890
LEAD, AI, NEW, WON, LOST = 80021038, 89992782, 76732734, 142, 143
HELD = 76732878                              # «консультация проведена»
AFTER = {HELD, 76732882, 76732886}           # она же, активный дожим, предоплата
TZ = 6 * 3600
WORK = (10, 20)      # рабочие часы, Бишкек; воскресенье выходной
WINDOW = 31          # сколько дней истории
CHAT_DAYS, CHAT_MIN = 2, 30
DAY = 86400


def day(t):
    return dt.datetime.fromtimestamp(t + TZ, dt.timezone.utc).strftime('%Y-%m-%d')


def work_minutes(a, b):
    """Минуты между a и b, попавшие в рабочие часы (Пн–Сб)."""
    total, d0 = 0, (a + TZ) // DAY
    for d in range(int(d0), int((b + TZ) // DAY) + 1):
        if (d + 3) % 7 == 6:        # 1970-01-01 был четверг; 6 = воскресенье
            continue
        s, e = d * DAY - TZ + WORK[0] * 3600, d * DAY - TZ + WORK[1] * 3600
        total += max(0, min(b, e) - max(a, s))
    return round(total / 60)


class Amo:
    def __init__(self, domain, token):
        self.base, self.token = f'https://{domain}/api/v4/', token
        self.lock, self.next, self.pool = threading.Lock(), 0.0, cf.ThreadPoolExecutor(8)

    def slot(self):
        """Не чаще 6 запросов в секунду на все потоки (лимит amoCRM — 7)."""
        with self.lock:
            t = max(time.monotonic(), self.next)
            self.next = t + 0.17
        time.sleep(max(0, t - time.monotonic()))

    def get(self, path, params):
        url = self.base + path + '?' + urllib.parse.urlencode(params)
        for n in range(6):
            self.slot()
            try:
                rq = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + self.token})
                with urllib.request.urlopen(rq, timeout=60) as r:
                    return None if r.status == 204 else json.load(r)
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    sys.exit('::error::amoCRM не принял токен (401): проверьте секрет AMO_TOKEN')
                if e.code not in (429, 500, 502, 503, 504) or n == 5:
                    raise
                time.sleep(2 ** n)
            except urllib.error.URLError:
                if n == 5:
                    raise
                time.sleep(2 ** n)

    def all(self, path, key, limit=250, **params):
        out, page, wave = [], 1, 1
        while True:                 # страницы берём пачками: 1, 2, 4, 8, 8…
            res = list(self.pool.map(lambda n: self.get(path, {**params, 'limit': limit, 'page': n}), range(page, page + wave)))
            for j in res:
                if not j:
                    return out
                out += j['_embedded'][key]
                if 'next' not in j.get('_links', {}):
                    return out
            page, wave = page + wave, min(8, wave * 2)


def closed_after(moves):
    """Сделки, закрытые после проведённой консультации: {id: (время, этап)}. Открытые заново не считаются."""
    held, last = set(), {}
    for e in sorted(moves, key=lambda e: e['created_at']):
        b, a = ((e.get(k) or [{}])[0].get('lead_status', {}) for k in ('value_before', 'value_after'))
        if a.get('pipeline_id', PIPE) != PIPE:
            continue
        i = e['entity_id']
        if b.get('id') in AFTER or a.get('id') == HELD:
            held.add(i)
        if a.get('id') in (WON, LOST):
            if i in held:
                last[i] = (e['created_at'], a['id'])
        else:
            last.pop(i, None)
    return last


def fetch(a, now):
    since = int(now - WINDOW * DAY)
    calls = []
    for kind in ('call_out', 'call_in'):
        for c in a.all('contacts/notes', 'notes', **{'filter[note_type]': kind, 'filter[updated_at][from]': since}):
            if c['created_at'] >= since:      # фильтр amo идёт по изменению, старые звонки убираем
                calls.append({**c, 'out': kind == 'call_out'})
    pipes = a.get('leads/pipelines/%d' % PIPE, {})
    stages = {s['id']: s['name'] for s in pipes['_embedded']['statuses']}
    active = []
    for s in stages:
        if s not in (NEW, WON, LOST) and stages[s] != 'Неразобранное':
            active += a.all('leads', 'leads', **{'with': 'contacts', 'filter[statuses][0][pipeline_id]': PIPE,
                                                 'filter[statuses][0][status_id]': s})
    ev = lambda t, frm: a.all('events', 'events', 100, **{'filter[type]': t, 'filter[created_at][from]': frm})
    chat_from = int(now - CHAT_DAYS * DAY)
    moves = ev('lead_status_changed', since)
    ids, owners = list(closed_after(moves)), {}
    for n in range(0, len(ids), 50):
        for l in a.all('leads', 'leads', **{f'filter[id][{k}]': i for k, i in enumerate(ids[n:n + 50])}):
            owners[l['id']] = l['responsible_user_id']
    return dict(
        owners=owners, users={u['id']: u['name'] for u in a.all('users', 'users')}, stages=stages, calls=calls, active=active,
        new=a.all('leads', 'leads', **{'with': 'contacts', 'filter[pipeline_id]': PIPE, 'filter[created_at][from]': since}),
        tasks=a.all('tasks', 'tasks', **{'filter[is_completed]': 0, 'filter[entity_type]': 'leads'}),
        moves=moves,
        chat=[(e['created_at'], e['entity_id'], e['type'] == 'incoming_chat_message')
              for t in ('incoming_chat_message', 'outgoing_chat_message') for e in ev(t, chat_from)
              if e['entity_type'] == 'lead'])


def compute(r, now):
    by_contact = collections.defaultdict(list)
    for c in r['calls']:
        if c['out']:
            by_contact[c['entity_id']].append(c)

    def first_call(lead, t0):
        cs = [c for k in lead['_embedded'].get('contacts') or [] for c in by_contact[k['id']] if c['created_at'] >= t0]
        return min(cs, key=lambda c: c['created_at'], default=None)

    days = collections.defaultdict(lambda: [0, 0, 0])      # заявки, передано, из них со звонком
    speed = []
    for l in r['new']:
        days[day(l['created_at'])][0] += 1
        c = first_call(l, l['created_at'])
        if c:
            t0, t1 = l['created_at'], c['created_at']
            speed.append([day(t0), c['created_by'], round((t1 - t0) / 60), work_minutes(t0, t1), l['id']])

    calls = collections.defaultdict(lambda: [0] * 6)       # исх, дозвон, вх, принято, секунды, >60с
    listen = []
    for c in r['calls']:
        p, x = c['params'], calls[day(c['created_at']), c['created_by']]
        sec, i = p.get('duration') or 0, 0 if c['out'] else 2
        x[i] += 1
        x[i + 1] += sec > 0
        x[4] += sec
        x[5] += sec > 60
        if sec > 60 and p.get('link'):
            listen.append([day(c['created_at']), c['created_by'], sec, c['entity_id']])

    has = {t['entity_id'] for t in r['tasks']}
    late = {t['entity_id'] for t in r['tasks'] if t['complete_till'] < now}
    waiting = {}
    for t, lead, inc in sorted(r['chat']):
        waiting[lead] = t if inc and not waiting.get(lead) else waiting[lead] if inc else None
    pool = {l['id']: l for l in r['new'] + r['active']}
    handed = {}
    for e in sorted(r['moves'], key=lambda e: e['created_at']):
        st = (e.get('value_after') or [{}])[0].get('lead_status', {}).get('id')
        if st in (LEAD, AI):
            handed.setdefault(e['entity_id'], e['created_at'])
    nocall = {}
    for i, t in handed.items():
        l = pool.get(i)
        if not l:
            continue
        days[day(t)][1] += 1
        if first_call(l, min(t, l['created_at'])):
            days[day(t)][2] += 1
        elif l['status_id'] not in (WON, LOST):
            nocall[i] = t

    deals = collections.defaultdict(lambda: [0] * 8)       # свежие 30 дней: всего, просроч., без задачи, >3 дн; затем старые
    problems = []
    active_ids = set()
    for l in r['active']:
        i = l['id']
        active_ids.add(i)
        fresh = now - l['created_at'] < 30 * DAY
        flags = ''.join(f for f, ok in (
            ('c', i in nocall), ('w', bool(waiting.get(i)) and now - waiting[i] > CHAT_MIN * 60),
            ('o', i in late), ('x', i not in has), ('s', now - l['updated_at'] > 3 * DAY)) if ok)
        x, k = deals[l['responsible_user_id']], 0 if fresh else 4
        for j, ok in enumerate((True, 'o' in flags, 'x' in flags, 's' in flags)):
            x[k + j] += ok
        if flags and (fresh or 'c' in flags or 'w' in flags):
            problems.append([i, l['responsible_user_id'], l['status_id'],
                             round((now - nocall.get(i, l['updated_at'])) / 3600), flags])
    for i, t in nocall.items():                            # вернули в «Заявки», но звонка так и не было
        if i not in active_ids:
            l = pool[i]
            problems.append([i, l['responsible_user_id'], l['status_id'], round((now - t) / 3600),
                             'c' + 'o' * (i in late) + 'x' * (i not in has)])
    closed = [[day(t), r['owners'].get(i, 0), int(st == WON), i] for i, (t, st) in closed_after(r['moves']).items()]
    return dict(v=1, closed=sorted(closed, reverse=True), updated=int(now), work=WORK, mgr=r['users'], stages=r['stages'], days=dict(days), speed=speed,
                calls=[[d, m, *v] for (d, m), v in sorted(calls.items())], deals=dict(deals),
                problems=sorted(problems, key=lambda p: -p[3]), listen=sorted(listen, key=lambda c: -c[2])[:300])


def encrypt(obj, password):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, iv = os.urandom(16), os.urandom(12)
    key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 300000, 32)
    ct = AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode(), None)
    return {k: base64.b64encode(v).decode() for k, v in (('salt', salt), ('iv', iv), ('ct', ct))}


if __name__ == '__main__':
    pw = os.environ.get('ROP_PASSWORD', '')
    if len(pw) < 12:
        sys.exit('::error::ROP_PASSWORD: нужен пароль от 12 символов — зашифрованный файл лежит в открытом доступе')
    if not os.environ.get('AMO_TOKEN'):
        sys.exit('::error::Не задан секрет AMO_TOKEN')
    now = time.time()
    data = compute(fetch(Amo(os.environ.get('AMO_DOMAIN', 'eliteacademykg.amocrm.ru'), os.environ['AMO_TOKEN'].strip()), now), now)
    data['trigger'] = os.environ.get('ROP_TRIGGER', '').strip()   # ключ кнопки «Обновить»: умеет только запускать Actions этого репозитория
    json.dump(encrypt(data, pw), open(os.environ.get('OUT', 'rop.enc.json'), 'w'))
    print('Готово: первых звонков', len(data['speed']), '· проблемных сделок', len(data['problems']))
