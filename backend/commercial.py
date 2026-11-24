"""Commercial extension: additive migrations, imports, real operations and own AI."""
import csv
import email
import io
import json
import re
import sqlite3
import uuid
from datetime import datetime, timedelta
from email.policy import default

from . import franca_ai as ai
from .connectors import Credentials, GoogleCalendar, Mail, RemoteError, email_address, mail_body
from .core import PHASES, Store, TZ, contact_key, fmt, norm, now, stamp
from .service import CommercialService
from .workspace import WorkspaceStore

RUNTIME = Credentials()
PHASES.update(goal='Objetivo comercial', timing='Prazo da melhoria')
PROFILE_FIELDS = ('email', 'segment', 'source', 'goal', 'timing', 'qualified', 'outcome', 'reason')
ALIASES = {
    'name': ('nome', 'nome do contato', 'contato nome', 'name'),
    'company': ('empresa', 'nome empresa', 'nome da empresa', 'razao social', 'company'),
    'contact': ('contato', 'telefone', 'telefone / contato', 'whatsapp', 'celular', 'phone'),
    'email': ('email', 'e-mail', 'correio'),
    'segment': ('segmento', 'nicho', 'segment'),
    'source': ('fonte', 'fonte de captacao', 'source'),
    'origin': ('origem', 'origin'), 'target': ('publico', 'perfil', 'target'),
    'owner': ('responsavel', 'owner'), 'tags': ('tags', 'etiquetas'),
}


def identity(value):
    value = str(value).strip()
    if '@' in value:
        return 'email:' + email_address(value)
    digits = re.sub(r'\D', '', value)
    if len(digits) in (10, 11):
        digits = '55' + digits
    return 'phone:' + digits if len(digits) >= 8 else ''


class GrowthStore(WorkspaceStore):
    def __init__(self, path):
        super().__init__(path)
        self.credentials = RUNTIME
        self._busy_cache = None
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS gf_profiles (
          lead_id INTEGER PRIMARY KEY REFERENCES leads(id), email TEXT NOT NULL DEFAULT '',
          segment TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '', goal TEXT NOT NULL DEFAULT '',
          timing TEXT NOT NULL DEFAULT '', qualified INTEGER NOT NULL DEFAULT 0,
          outcome TEXT NOT NULL DEFAULT 'open', reason TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS gf_events (
          id INTEGER PRIMARY KEY, lead_id INTEGER NOT NULL REFERENCES leads(id), kind TEXT NOT NULL,
          mode TEXT NOT NULL, acquisition TEXT NOT NULL, created TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS gf_events_date ON gf_events(created,kind,mode);
        CREATE TABLE IF NOT EXISTS gf_imports (
          id TEXT PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'preview',
          created TEXT NOT NULL, result TEXT NOT NULL DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS gf_examples (
          id INTEGER PRIMARY KEY, text TEXT NOT NULL, label TEXT NOT NULL, UNIQUE(text,label));
        CREATE TABLE IF NOT EXISTS gf_models (
          id INTEGER PRIMARY KEY, examples TEXT NOT NULL, created TEXT NOT NULL, evaluation TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS gf_knowledge (
          id INTEGER PRIMARY KEY, question TEXT NOT NULL, answer TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS gf_mail (
          id TEXT PRIMARY KEY, lead_id INTEGER NOT NULL REFERENCES leads(id), direction TEXT NOT NULL,
          recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, mode TEXT NOT NULL,
          status TEXT NOT NULL, error TEXT NOT NULL DEFAULT '', external_id TEXT NOT NULL UNIQUE,
          reply_to TEXT NOT NULL DEFAULT '', based_on TEXT NOT NULL DEFAULT '', plan TEXT NOT NULL DEFAULT '{}',
          applied INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL, updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS gf_receipts (
          account TEXT NOT NULL, validity TEXT NOT NULL, uid INTEGER NOT NULL,
          PRIMARY KEY(account,validity,uid));
        CREATE TABLE IF NOT EXISTS gf_cursors (
          account TEXT PRIMARY KEY, validity TEXT NOT NULL, uid INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS gf_calendar (
          meeting_id INTEGER PRIMARY KEY REFERENCES meetings(id), event_id TEXT NOT NULL UNIQUE,
          operation TEXT NOT NULL DEFAULT 'upsert', status TEXT NOT NULL DEFAULT 'pending',
          attendee TEXT NOT NULL DEFAULT '', error TEXT NOT NULL DEFAULT '', link TEXT NOT NULL DEFAULT '',
          updated TEXT NOT NULL, calendar_id TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS gf_system (key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS gf_ready (lead_id INTEGER PRIMARY KEY REFERENCES leads(id));
        CREATE TABLE IF NOT EXISTS gf_attempts (id INTEGER PRIMARY KEY, mail_id TEXT NOT NULL REFERENCES gf_mail(id), created TEXT NOT NULL);
        ''')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO gf_system VALUES (?,?)', ('installation', uuid.uuid4().hex))
            if not self.db.execute('SELECT id FROM gf_knowledge LIMIT 1').fetchone():
                self.db.executemany('INSERT INTO gf_knowledge(question,answer) VALUES (?,?)', [
                    ('serviços marketing comercial aquisição clientes grupo frança', 'O Grupo França estrutura o crescimento comercial com consultoria, marketing e execução comercial. O Igor avalia o cenário para definir o escopo.'),
                    ('preço valor custo orçamento quanto custa', 'O escopo e os valores são definidos pelo Igor conforme a necessidade da empresa. Não há preço fixo aprovado nesta base.'),
                    ('garantia resultados cases prazo retorno', 'Não prometemos resultados garantidos. O Igor pode avaliar os objetivos e os limites do trabalho com você.')])

    def config(self):
        config = super().config()
        if not self.db.execute("SELECT 1 FROM settings WHERE key='provider'").fetchone():
            config['provider'] = 'França IA'
        return config

    def profile(self, lid):
        row = self.db.execute('SELECT * FROM gf_profiles WHERE lead_id=?', (lid,)).fetchone()
        result = {key: '' for key in PROFILE_FIELDS}
        result.update(qualified=0, outcome='open', lead_id=lid)
        if row:
            result.update(dict(row))
        return result

    def save_profile(self, lid, values):
        clean = {key: values[key] for key in PROFILE_FIELDS if key in values}
        if clean:
            with self.db:
                self.db.execute('INSERT OR IGNORE INTO gf_profiles(lead_id) VALUES (?)', (lid,))
                self.db.execute('UPDATE gf_profiles SET ' + ','.join(key + '=?' for key in clean) + ' WHERE lead_id=?', [*clean.values(), lid])

    def event(self, lid, kind, mode):
        source = self.profile(lid)['source'] or self.lead(lid)['origin']
        with self.db:
            self.db.execute('INSERT INTO gf_events(lead_id,kind,mode,acquisition,created) VALUES (?,?,?,?,?)',
                            (lid, kind, mode, source, stamp()))

    def stop_contact(self, lid):
        self.update(lid, blocked=1, paused=1, phase='stopped', followup='')
        with self.db:
            self.db.execute("UPDATE cadence_runs SET status='cancelled' WHERE lead_id=? AND status='active'", (lid,))
            self.db.execute("UPDATE gf_mail SET status='cancelled',error='Contato bloqueado',updated=? WHERE lead_id=? AND status IN ('draft','failed')", (stamp(), lid))

    def duplicate(self, row, exclude=0):
        keys = {identity(row.get(key, '')) for key in ('contact', 'email')} - {''}
        for lead in self.leads():
            if lead['id'] == exclude:
                continue
            info = self.profile(lead['id'])
            if keys & ({identity(lead['contact']), identity(info['email'])} - {''}):
                return lead['id']
            if not keys and not (lead['contact'] or info['email']) and norm(row.get('company', '')) and norm(row.get('company', '')) == norm(lead['company']) and norm(row.get('name', '')) == norm(lead['name']):
                return lead['id']
        return None

    def validate_profile(self, values):
        clean = {key: str(values.get(key, '')).strip() for key in ALIASES}
        if not (clean['name'] or clean['company']):
            raise ValueError('Informe o nome ou a empresa.')
        if any(len(value) > (300 if key == 'tags' else 160) for key, value in clean.items()):
            raise ValueError('Campos de cadastro excedem o tamanho permitido.')
        clean['origin'] = clean['origin'].capitalize() or 'Outbound'
        clean['target'] = clean['target'].upper() or 'Ambos'
        if clean['target'] == 'AMBOS':
            clean['target'] = 'Ambos'
        if clean['origin'] not in ('Inbound', 'Outbound') or clean['target'] not in ('B2B', 'B2C', 'Ambos'):
            raise ValueError('Confira Origem (Inbound/Outbound) e Público (B2B/B2C/Ambos).')
        if clean['email']:
            clean['email'] = email_address(clean['email'])
        elif '@' in clean['contact']:
            clean['email'] = email_address(clean['contact'])
        if clean['contact'] and not identity(clean['contact']):
            raise ValueError('Informe um telefone com DDD ou um e-mail no campo de contato.')
        clean['owner'] = clean['owner'] or 'Igor França'
        return clean

    def insert_profile(self, row):
        cursor = self.db.execute('''INSERT INTO leads(name,company,contact,contact_key,origin,target,phase,created,updated)
          VALUES (?,?,?,?,?,?,?,?,?)''', (row['name'], row['company'], row['contact'] or row['email'],
          contact_key(row['contact'] or row['email']), row['origin'], row['target'],
          'opening' if row['origin'] == 'Outbound' else 'need', stamp(), stamp()))
        lid = cursor.lastrowid
        self.db.execute('INSERT INTO lead_meta(lead_id,tags,owner) VALUES (?,?,?)', (lid, row['tags'], row['owner']))
        self.db.execute('INSERT INTO gf_profiles(lead_id,email,segment,source) VALUES (?,?,?,?)', (lid, row['email'], row['segment'], row['source']))
        self.db.execute('INSERT INTO messages(lead_id,role,text,created,provider) VALUES (?,?,?,?,?)',
                        (lid, 'assistant', self.config()[row['origin'].lower()], stamp(), 'Rascunho de abordagem · não enviado'))
        return lid

    def import_preview(self, data):
        text = str(data.get('csv', '')).lstrip('\ufeff')
        if not text.strip() or len(text) > 800000:
            raise ValueError('Envie um CSV UTF-8 de até 800 mil caracteres e 500 contatos.')
        try:
            dialect = csv.Sniffer().sniff(text[:12000], delimiters=';,\t')
            reader = csv.DictReader(io.StringIO(text), dialect=dialect)
            headers = reader.fieldnames or []
            if len(headers) != len(set(headers)) or not headers:
                raise ValueError('Cabeçalhos vazios ou repetidos.')
            mapping = data.get('mapping') or {key: next((h for h in headers if norm(h) in names), '') for key, names in ALIASES.items()}
            rows, seen = [], set()
            for number, raw in enumerate(reader, 2):
                if number > 501:
                    raise ValueError('Divida o arquivo em lotes de até 500 contatos.')
                if not any(str(value or '').strip() for value in raw.values()):
                    continue
                row = {key: raw.get(mapping.get(key), '') or '' for key in ALIASES}
                item = {'line': number, 'row': row, 'status': 'ready', 'reason': ''}
                try:
                    row = self.validate_profile(row)
                    item['row'] = row
                    keys = {identity(row['contact']), identity(row['email'])} - {''}
                    fallback = 'name:' + norm(row['company'] + '|' + row['name'])
                    used = keys or {fallback}
                    duplicate = self.duplicate(row)
                    if duplicate or used & seen:
                        item.update(status='duplicate', reason=f'Contato já cadastrado (ID {duplicate}).' if duplicate else 'Repetido neste arquivo.')
                    seen.update(used)
                except ValueError as exc:
                    item.update(status='invalid', reason=str(exc))
                rows.append(item)
        except csv.Error:
            raise ValueError('CSV inválido. Use cabeçalhos e separador vírgula, ponto e vírgula ou tabulação.') from None
        if not rows:
            raise ValueError('O arquivo não contém contatos.')
        batch = uuid.uuid4().hex
        with self.db:
            self.db.execute('INSERT INTO gf_imports(id,payload,created) VALUES (?,?,?)', (batch, json.dumps(rows, ensure_ascii=False), stamp()))
        return {'batch': batch, 'headers': headers, 'mapping': mapping, 'rows': rows}

    def import_commit(self, batch):
        try:
            self.db.execute('BEGIN IMMEDIATE')
            record = self.db.execute('SELECT * FROM gf_imports WHERE id=?', (batch,)).fetchone()
            if not record:
                raise ValueError('Prévia não encontrada. Analise o arquivo novamente.')
            if record['status'] == 'done':
                self.db.commit()
                return json.loads(record['result'])
            result = {'created': 0, 'skipped': 0, 'ids': []}
            for item in json.loads(record['payload']):
                if item['status'] != 'ready' or self.duplicate(item['row']):
                    result['skipped'] += 1
                    continue
                result['ids'].append(self.insert_profile(item['row']))
                result['created'] += 1
            self.db.execute("UPDATE gf_imports SET status='done',result=? WHERE id=?", (json.dumps(result), batch))
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            raise

    def calendar(self):
        return GoogleCalendar(self.credentials)

    def validate_slot(self, dt, config, lid=None):
        Store.validate_slot(self, dt, config, lid)
        if self.credentials.ready('google'):
            if self._busy_cache is None:
                current = self.db.execute('SELECT c.event_id FROM gf_calendar c JOIN meetings m ON m.id=c.meeting_id WHERE m.lead_id=? AND m.active=1', (lid or -1,)).fetchone()
                busy = self.calendar().busy(dt, dt + timedelta(minutes=30), current['event_id'] if current else '')
            else:
                busy = self._busy_cache
            if any(start < dt + timedelta(minutes=30) and end > dt for start, end in busy):
                raise ValueError('Este horário está ocupado no Google Calendar.')

    def slots(self, config, lid):
        try:
            if self.credentials.ready('google'):
                current = self.db.execute('SELECT c.event_id FROM gf_calendar c JOIN meetings m ON m.id=c.meeting_id WHERE m.lead_id=? AND m.active=1', (lid,)).fetchone()
                self._busy_cache = self.calendar().busy(now(), now() + timedelta(days=16), current['event_id'] if current else '')
            return Store.slots(self, config, lid)
        finally:
            self._busy_cache = None

    def reserve(self, lid, value, config, source='test', attendee='', authorization=None, on_reserved=None):
        # External availability is read before the SQLite transaction, then local conflicts are rechecked inside it.
        if authorization: authorization()
        dt = datetime.fromisoformat(value)
        same = self.db.execute('SELECT id FROM meetings WHERE lead_id=? AND active=1 AND start=?', (lid, value)).fetchone()
        if same:
            link = self.db.execute('SELECT * FROM gf_calendar WHERE meeting_id=?', (same['id'],)).fetchone()
            if source != 'real' or (link and link['status'] != 'local_test'):
                if authorization: authorization()
                if source == 'real' and link and link['attendee'] != attendee:
                    with self.db:
                        self.db.execute("UPDATE gf_calendar SET attendee=?,status='pending',updated=? WHERE meeting_id=?", (attendee, stamp(), same['id']))
                if on_reserved:
                    with self.db: on_reserved(same['id'])
                return
        self.validate_slot(dt, config, lid)
        try:
            self.db.execute('BEGIN IMMEDIATE')
            if authorization: authorization()
            Store.validate_slot(self, dt, config, lid)
            self.db.execute("UPDATE gf_calendar SET operation='cancel',status='pending',updated=? WHERE status<>'local_test' AND meeting_id IN (SELECT id FROM meetings WHERE lead_id=? AND active=1)", (stamp(), lid))
            self.db.execute('UPDATE meetings SET active=0 WHERE lead_id=?', (lid,))
            meeting = self.db.execute('INSERT INTO meetings(lead_id,start,end) VALUES (?,?,?)', (lid, value, (dt + timedelta(minutes=30)).isoformat())).lastrowid
            self.db.execute('INSERT INTO gf_calendar(meeting_id,event_id,attendee,updated,calendar_id,status) VALUES (?,?,?,?,?,?)',
                            (meeting, 'gf' + uuid.uuid4().hex, attendee, stamp(), self.credentials.get('GF_GOOGLE_CALENDAR_ID', 'primary') if self.credentials.ready('google') else '', 'pending' if source=='real' else 'local_test'))
            if hasattr(self,'google_user_id'):
                self.db.execute('UPDATE gf_calendar SET google_user_id=? WHERE meeting_id=?',(self.google_user_id,meeting))
            self.db.execute("UPDATE leads SET phase='booked',proposed=?,followup='',updated=? WHERE id=?", (value, stamp(), lid))
            if on_reserved: on_reserved(meeting)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.event(lid, 'meeting_booked', source)

    def cancel_meetings(self, lid):
        with self.db:
            self.db.execute("UPDATE gf_calendar SET operation='cancel',status='pending',updated=? WHERE status<>'local_test' AND meeting_id IN (SELECT id FROM meetings WHERE lead_id=? AND active=1)", (stamp(), lid))
            self.db.execute('UPDATE meetings SET active=0 WHERE lead_id=?', (lid,))
        self.event(lid, 'meeting_cancelled', 'real')

    def sync_calendar(self, lead_id=None, authorization=None):
        if not self.credentials.ready('google'):
            raise ValueError('Configure a autorização Google antes de sincronizar.')
        count, errors = 0, []
        installation = self.db.execute("SELECT value FROM gf_system WHERE key='installation'").fetchone()[0]
        current_calendar = self.credentials.get('GF_GOOGLE_CALENDAR_ID', 'primary')
        rows = self.db.execute("SELECT c.*,m.lead_id,m.start,m.end FROM gf_calendar c JOIN meetings m ON m.id=c.meeting_id WHERE c.status IN ('pending','error') ORDER BY CASE c.operation WHEN 'cancel' THEN 0 ELSE 1 END,c.meeting_id").fetchall()
        for record in rows:
            row = dict(record)
            if lead_id is not None and row['lead_id']!=lead_id: continue
            if hasattr(self,'google_user_id') and row['google_user_id']!=self.google_user_id: continue
            try:
                if row['calendar_id'] and row['calendar_id'] != current_calendar:
                    raise ValueError('A reserva pertence a outra agenda. Reconecte a agenda original antes de sincronizar.')
                if row['operation'] != 'cancel':
                    self.validate_slot(datetime.fromisoformat(row['start']), self.config(), row['lead_id'])
                if row['operation']!='cancel' and self.lead(row['lead_id'])['blocked']:
                    raise ValueError('Contato bloqueado. Nenhum novo convite será enviado.')
                if authorization: authorization()
                result = self.calendar().sync(row, self.lead(row['lead_id']), installation)
                with self.db:
                    self.db.execute("UPDATE gf_calendar SET status='synced',error='',link=?,updated=?,calendar_id=? WHERE meeting_id=?",
                                    (result.get('htmlLink', ''), stamp(), current_calendar, row['meeting_id']))
                count += 1
            except ValueError as exc:
                errors.append(str(exc))
                with self.db:
                    self.db.execute("UPDATE gf_calendar SET status='error',error=?,updated=? WHERE meeting_id=?", (str(exc), stamp(), row['meeting_id']))
        return {'synced': count, 'errors': errors}

    def summary(self, lid):
        info = self.profile(lid)
        original = Store.summary(self, lid).split('Sem sincronização externa;')[0]
        status = self.db.execute('SELECT status,error FROM gf_calendar WHERE meeting_id IN (SELECT id FROM meetings WHERE lead_id=? AND active=1)', (lid,)).fetchone()
        return original + f"\nOBJETIVO RELATADO\n{info['goal'] or 'Não informado'}\nPRAZO RELATADO\n{info['timing'] or 'Não informado'}\nAGENDA EXTERNA\n" + (status['status'] if status else 'Sem sincronização registrada')

    def reconcile_calendar(self):
        if not self.credentials.ready('google'):
            raise ValueError('Configure a autorização Google antes de reconciliar.')
        updated, errors = 0, []
        rows = self.db.execute("SELECT c.*,m.lead_id,m.start,m.end FROM gf_calendar c JOIN meetings m ON m.id=c.meeting_id WHERE m.active=1 AND c.status='synced' AND c.operation='upsert'").fetchall()
        calendar_id = self.credentials.get('GF_GOOGLE_CALENDAR_ID', 'primary')
        for row in rows:
            if hasattr(self,'google_user_id') and row['google_user_id']!=self.google_user_id: continue
            if row['calendar_id'] != calendar_id:
                continue
            try:
                try:
                    remote = self.calendar().request('/events/' + row['event_id'])
                except RemoteError as exc:
                    if exc.status not in (404, 410):
                        raise
                    remote = {'status': 'cancelled'}
                if remote.get('status') == 'cancelled':
                    with self.db:
                        self.db.execute('UPDATE meetings SET active=0 WHERE id=?', (row['meeting_id'],))
                        self.db.execute("UPDATE gf_calendar SET status='remote_cancelled',updated=? WHERE meeting_id=?", (stamp(), row['meeting_id']))
                    store_lead = self.lead(row['lead_id'])
                    self.update(row['lead_id'], phase='stopped' if store_lead['blocked'] else 'invite', proposed='', offered='[]')
                    self.event(row['lead_id'], 'meeting_cancelled', 'real')
                    updated += 1
                    continue
                def local(part):
                    if 'dateTime' not in part:
                        raise ValueError('O evento foi convertido em dia inteiro. Ajuste o horário no Google antes de reconciliar.')
                    return datetime.fromisoformat(part['dateTime'].replace('Z', '+00:00')).astimezone(TZ).replace(tzinfo=None)
                start, end = local(remote['start']), local(remote['end'])
                if start.isoformat() == row['start'] and end.isoformat() == row['end']:
                    continue
                if end - start != timedelta(minutes=30):
                    raise ValueError('O evento externo deixou de ter 30 minutos. Ajuste a duração no Google.')
                Store.validate_slot(self, start, self.config(), row['lead_id'])
                with self.db:
                    self.db.execute('UPDATE meetings SET start=?,end=? WHERE id=?', (start.isoformat(), end.isoformat(), row['meeting_id']))
                self.update(row['lead_id'], proposed=start.isoformat())
                updated += 1
            except (ValueError, KeyError) as exc:
                errors.append(str(exc))
        return {'updated': updated, 'errors': errors}

    def snapshot(self):
        model = self.db.execute('SELECT id,created,evaluation FROM gf_models ORDER BY id DESC LIMIT 1').fetchone()
        return {'profiles': {str(r['lead_id']): dict(r) for r in self.db.execute('SELECT * FROM gf_profiles')},
                'real_lead_ids': [r[0] for r in self.db.execute("SELECT lead_id FROM gf_ready UNION SELECT lead_id FROM gf_mail WHERE direction='in' OR status IN ('sent','unknown','sending')")],
                'mail': [dict(r) for r in self.db.execute('SELECT id,lead_id,direction,recipient,subject,body,mode,status,error,external_id,created,updated FROM gf_mail ORDER BY created DESC,id DESC LIMIT 300')],
                'calendar': [dict(r) for r in self.db.execute('SELECT * FROM gf_calendar ORDER BY meeting_id DESC LIMIT 500')],
                'knowledge': [dict(r) for r in self.db.execute('SELECT * FROM gf_knowledge WHERE active=1')],
                'examples': [dict(r) for r in self.db.execute('SELECT * FROM gf_examples ORDER BY id DESC LIMIT 200')],
                'model': dict(model) if model else None, 'connections': self.credentials.public()}

    def metrics(self, start, end, source='', lead_ids=None):
        try:
            lower = datetime.fromisoformat(start).date().isoformat()
            upper = (datetime.fromisoformat(end).date() + timedelta(days=1)).isoformat()
            if lower >= upper:
                raise ValueError()
        except ValueError:
            raise ValueError('Informe um período de datas válido.') from None
        params = [lower, upper]
        sql = "SELECT * FROM gf_events WHERE (mode='real' OR (mode='manual' AND kind IN ('won','qualified'))) AND created>=? AND created<?"
        if source:
            sql += ' AND acquisition=?'
            params.append(source)
        rows = [dict(r) for r in self.db.execute(sql, params) if (lead_ids is None or r['lead_id'] in lead_ids) and (r['kind']!='won' or self.profile(r['lead_id'])['outcome']=='won')]
        counts = {kind: len({r['lead_id'] for r in rows if r['kind'] == kind}) for kind in ('sent', 'received', 'qualified', 'meeting_booked', 'won')}
        first = {}
        for row in rows:
            if row['kind'] == 'sent':
                key = (row['created'], row['id'])
                first[row['lead_id']] = min(key, first.get(row['lead_id'], key))
        cohort = {kind: len({r['lead_id'] for r in rows if r['kind'] == kind and r['lead_id'] in first and (r['created'],r['id']) >= first[r['lead_id']]}) for kind in ('received', 'qualified', 'meeting_booked', 'won')}
        daily = {}
        for row in rows:
            day = row['created'][:10]
            daily.setdefault(day, {'sent': 0, 'received': 0})
            if row['kind'] in ('sent', 'received'):
                daily[day][row['kind']] += 1
        whatsapp_failures=0
        if self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='wa_sends'").fetchone():
            whatsapp_failures=sum(1 for r in self.db.execute("SELECT w.lead_id,COALESCE(NULLIF(p.source,''),l.origin) acquisition FROM wa_sends w JOIN leads l ON l.id=w.lead_id LEFT JOIN gf_profiles p ON p.lead_id=l.id WHERE w.purpose='operational' AND w.status IN ('failed','unknown') AND w.created>=? AND w.created<?",(lower,upper)) if (lead_ids is None or r['lead_id'] in lead_ids) and (not source or r['acquisition']==source))
        return {'counts': counts, 'cohort': cohort, 'approached': len(first), 'daily': daily,
                'sources': sorted({r['acquisition'] for r in self.db.execute("SELECT lead_id,acquisition FROM gf_events WHERE mode='real' OR (mode='manual' AND kind IN ('won','qualified'))") if lead_ids is None or r['lead_id'] in lead_ids}),
                'failures': whatsapp_failures + sum(1 for r in self.db.execute("SELECT m.lead_id,COALESCE(NULLIF(p.source,''),l.origin) acquisition FROM gf_mail m JOIN leads l ON l.id=m.lead_id LEFT JOIN gf_profiles p ON p.lead_id=l.id WHERE m.direction='out' AND m.status IN ('failed','unknown') AND m.created>=? AND m.created<?",(lower,upper)) if (lead_ids is None or r['lead_id'] in lead_ids) and (not source or r['acquisition']==source))}


class GrowthService(CommercialService):
    def execute(self, store, data):
        action = data.get('action', '')
        if not isinstance(action, str):
            raise ValueError('Ação inválida.')
        if action.startswith('gf_'):
            return self.feature(store, data)
        if action in ('send', 'retry') and (store.db.execute("SELECT 1 FROM gf_mail WHERE lead_id=? AND (direction='in' OR status IN ('sent','unknown','sending')) LIMIT 1", (int(data.get('id', 0)),)).fetchone() or store.db.execute('SELECT 1 FROM gf_ready WHERE lead_id=?',(int(data.get('id',0)),)).fetchone()):
            raise ValueError('Este contato possui atividade real de e-mail. Continue na tela Integrações; o simulador fica separado da operação real.')
        if action == 'block':
            result = super().execute(store, data)
            store.stop_contact(int(data['id']))
            return result
        if action == 'cancel':
            lid = int(data.get('id', 0))
            meeting = store.db.execute('SELECT id FROM meetings WHERE id=? AND lead_id=? AND active=1', (int(data.get('meeting', 0)), lid)).fetchone()
            if not meeting:
                raise ValueError('Reserva não encontrada.')
            store.cancel_meetings(lid)
            store.update(lid, phase='invite', proposed='', offered='[]')
            return {'ok': True}
        if action in ('send', 'retry') and store.config()['provider'] == 'França IA' and not data.get('manual'):
            lid = int(data.get('id', 0))
            lead = store.lead(lid)
            if not lead or lead['paused'] or lead['blocked']:
                raise ValueError('Selecione um contato disponível e retome a SDR.')
            messages = store.messages(lid)
            usable = [m for m in messages if m['role'] != 'error']
            if action == 'send':
                text = str(data.get('text', '')).strip()
                if not 0 < len(text) <= 4000:
                    raise ValueError('Envie de 1 a 4.000 caracteres.')
                if usable and usable[-1]['role'] == 'user':
                    raise ValueError('Há uma resposta pendente. Tente novamente antes de enviar outra mensagem.')
                store.message(lid, 'user', text, 'Teste web')
            else:
                if not usable or usable[-1]['role'] != 'user':
                    raise ValueError('Não há mensagem pendente.')
                text = usable[-1]['text']
            result = ai.plan(store, lid, text)
            ai.apply_plan(store, lid, result, 'test')
            store.message(lid, 'assistant', result['answer'], 'França IA · teste local')
            return {'ok': True}
        return super().execute(store, data)

    def feature(self, store, data):
        action = data['action']
        if action == 'gf_import_preview':
            return store.import_preview(data)
        if action == 'gf_import_commit':
            return store.import_commit(str(data.get('batch', '')))
        if action == 'gf_profile':
            row = store.validate_profile(data)
            lid = int(data.get('id') or 0)
            if lid and not store.lead(lid):
                raise ValueError('Contato não encontrado.')
            duplicate = store.duplicate(row, lid)
            if duplicate:
                raise ValueError(f'Contato duplicado. Já existe no cadastro {duplicate}.')
            if not lid:
                with store.db:
                    lid = store.insert_profile(row)
            else:
                store.update(lid, **{k: row[k] for k in ('name', 'company', 'origin', 'target')}, contact=row['contact'] or row['email'], contact_key=contact_key(row['contact'] or row['email']))
                store.save_profile(lid, {k: row[k] for k in ('email', 'segment', 'source')})
                with store.db:
                    store.db.execute('INSERT OR REPLACE INTO lead_meta VALUES (?,?,?)', (lid, row['tags'], row['owner']))
            return {'id': lid}
        if action == 'gf_metrics':
            return store.metrics(str(data.get('start', '')), str(data.get('end', '')), str(data.get('source', '')))
        if action == 'gf_outcome':
            lid = int(data.get('id', 0))
            outcome = data.get('outcome')
            if not store.lead(lid) or outcome not in ('open', 'won', 'lost'):
                raise ValueError('Contato ou resultado inválido.')
            previous = store.profile(lid)['outcome']
            store.save_profile(lid, {'outcome': outcome, 'reason': str(data.get('reason', '')).strip()[:1000]})
            if outcome != previous:
                store.event(lid, outcome, 'real')
            return {'ok': True}
        if action == 'gf_ai_test':
            text = str(data.get('text', '')).strip()[:4000]
            if not text:
                raise ValueError('Informe uma mensagem para testar.')
            result = ai.classify(store, text)
            result['answer'], result['knowledge_id'] = ai.approved_answer(store, text)
            return result
        if action == 'gf_example':
            text, label = str(data.get('text', '')).strip(), data.get('label')
            if not 2 <= len(text) <= 4000 or label not in ai.INTENTS:
                raise ValueError('Informe um exemplo e uma intenção válida.')
            with store.db:
                store.db.execute('DELETE FROM gf_examples WHERE text=?', (text,))
                store.db.execute('INSERT OR IGNORE INTO gf_examples(text,label) VALUES (?,?)', (text, label))
            return {'ok': True}
        if action == 'gf_train':
            examples = [(text, label) for label, texts in ai.SEEDS.items() for text in texts]
            corrected = {r['text']: r['label'] for r in store.db.execute('SELECT * FROM gf_examples')}
            examples = [(text, label) for text, label in examples if text not in corrected] + list(corrected.items())
            model = ai.IntentModel(examples)
            evaluation = [{'text': text, 'expected': label, **model.predict(text)} for text, label in ai.EVALUATION]
            with store.db:
                version = store.db.execute('INSERT INTO gf_models(examples,created,evaluation) VALUES (?,?,?)', (json.dumps(examples, ensure_ascii=False), stamp(), json.dumps(evaluation, ensure_ascii=False))).lastrowid
            return {'version': version, 'examples': len(examples), 'evaluation': evaluation}
        if action == 'gf_knowledge':
            if data.get('remove'):
                with store.db:
                    store.db.execute('UPDATE gf_knowledge SET active=0 WHERE id=?', (int(data['remove']),))
            else:
                question, answer = str(data.get('question', '')).strip(), str(data.get('answer', '')).strip()
                if not question or not answer or len(question) > 1000 or len(answer) > 3000:
                    raise ValueError('Informe a pergunta (até 1.000 caracteres) e a resposta aprovada (até 3.000).')
                with store.db:
                    store.db.execute('INSERT INTO gf_knowledge(question,answer) VALUES (?,?)', (question, answer))
            return {'ok': True}
        if action == 'gf_google_config':
            store.credentials.configure_google(data)
            return {'ok':True}
        if action == 'gf_google_forget':
            store.credentials.forget_google()
            return {'ok':True}
        if action == 'gf_credentials':
            store.credentials.configure(data)
            return {'ok': True}
        if action == 'gf_forget':
            store.credentials.forget()
            return {'ok': True}
        if action == 'gf_google_authorize':
            return {'url': store.credentials.authorization_url()}
        if action == 'gf_automation':
            enabled = data.get('enabled')
            limit = int(data.get('limit',40))
            calendar = bool(data.get('calendar'))
            if not isinstance(enabled,bool) or not 1<=limit<=500:
                raise ValueError('Informe o modo de atendimento e um limite diário de 1 a 500 tentativas.')
            if enabled and not all(store.credentials.ready(kind) and kind in store.credentials.checked for kind in ('smtp','imap')):
                raise ValueError('Teste e autentique SMTP e IMAP antes de ativar as respostas automáticas.')
            if enabled and calendar and not (store.credentials.ready('google') and 'google' in store.credentials.checked):
                raise ValueError('Teste a agenda Google antes de ativar a sincronização automática.')
            store.credentials.automation.update(enabled=enabled,limit=limit,calendar=calendar,last_error='')
            return {'ok': True}
        if action == 'gf_ai_export':
            return {'engine': 'França IA / Naive Bayes', 'examples': ai.dataset(store),
                    'knowledge': store.snapshot()['knowledge'], 'intents': ai.INTENTS}
        if action == 'gf_connection_test':
            kind = data.get('kind')
            try:
                if kind == 'smtp':
                    connection = Mail(store.credentials).smtp()
                    connection.noop()
                    connection.close()
                elif kind == 'imap':
                    connection = Mail(store.credentials).imap()
                    connection.logout()
                elif kind == 'google':
                    store.calendar().request()
                else:
                    raise ValueError('Conexão inválida.')
            except Exception:
                raise ValueError('Não foi possível autenticar ou testar essa conexão. Confira as credenciais e o acesso à rede.') from None
            store.credentials.checked[kind] = stamp()
            return {'ok': True}
        if action == 'gf_mail_poll':
            return self.poll(store)
        if action == 'gf_start_real':
            lid = int(data.get('id', 0))
            lead = store.lead(lid)
            if not lead or lead['blocked']:
                raise ValueError('Selecione um contato disponível.')
            if store.db.execute('SELECT 1 FROM gf_ready WHERE lead_id=?',(lid,)).fetchone() or store.db.execute("SELECT 1 FROM gf_mail WHERE lead_id=? AND direction='out' AND status IN ('sent','unknown','sending') LIMIT 1", (lid,)).fetchone():
                return {'ok': True}
            if store.db.execute("SELECT 1 FROM gf_calendar c JOIN meetings m ON m.id=c.meeting_id WHERE m.lead_id=? AND m.active=1 AND c.status<>'local_test'", (lid,)).fetchone():
                raise ValueError('Este contato tem uma reserva operacional. Continue manualmente para preservar a agenda.')
            with store.db:
                store.db.execute('INSERT OR IGNORE INTO gf_ready VALUES (?)', (lid,))
                store.db.execute("UPDATE meetings SET active=0 WHERE lead_id=? AND id NOT IN (SELECT meeting_id FROM gf_calendar WHERE status<>'local_test')", (lid,))
                store.db.execute("UPDATE gf_calendar SET status='cancelled_test' WHERE meeting_id IN (SELECT id FROM meetings WHERE lead_id=? AND active=0) AND status='local_test'", (lid,))
                store.db.execute("UPDATE gf_mail SET status='cancelled',updated=? WHERE lead_id=? AND status IN ('draft','failed')", (stamp(),lid))
            store.update(lid, phase='opening' if lead['origin']=='Outbound' else 'need', need='', offered='[]', proposed='', paused=0)
            store.save_profile(lid, {'goal':'','timing':'','qualified':0})
            return {'ok': True}
        if action == 'gf_mail_draft':
            return self.draft(store, data)
        if action == 'gf_mail_send':
            return self.dispatch(store, str(data.get('mail', '')), bool(data.get('confirmed')))
        if action == 'gf_mail_cancel':
            with store.db:
                store.db.execute("UPDATE gf_mail SET status='cancelled',updated=? WHERE id=? AND status IN ('draft','failed') AND applied=0", (stamp(), str(data.get('mail', ''))))
            return {'ok': True}
        if action == 'gf_mail_reconcile':
            row = store.db.execute("SELECT * FROM gf_mail WHERE id=? AND status='unknown'", (str(data.get('mail', '')),)).fetchone()
            if not row or data.get('resolution') not in ('sent', 'failed'):
                raise ValueError('Selecione um envio incerto e o resultado conferido na caixa de e-mail.')
            status = data['resolution']
            if status == 'sent':
                self.sent(store, dict(row))
            else:
                with store.db:
                    store.db.execute("UPDATE gf_mail SET status='failed',error='Conferido manualmente: não enviado',updated=? WHERE id=?", (stamp(), row['id']))
            return {'ok': True}
        if action == 'gf_slots':
            lid = int(data.get('id', 0))
            if not store.lead(lid):
                raise ValueError('Contato inválido.')
            return {'slots': store.slots(store.config(), lid)}
        if action == 'gf_book':
            lid = int(data.get('id', 0))
            lead = store.lead(lid)
            if not lead or lead['blocked']:
                raise ValueError('Selecione um contato disponível.')
            attendee = str(data.get('attendee', '')).strip()
            if attendee:
                attendee = email_address(attendee)
            value = datetime.fromisoformat(str(data.get('start', ''))).replace(second=0, microsecond=0).isoformat()
            store.reserve(lid, value, store.config(), source='real', attendee=attendee)
            return {'ok': True}
        if action == 'gf_sync':
            return store.sync_calendar()
        if action == 'gf_calendar_read':
            return store.reconcile_calendar()
        raise ValueError('Operação comercial não reconhecida.')

    def draft(self, store, data):
        lid = int(data.get('id', 0))
        lead = store.lead(lid)
        if not lead or lead['blocked']:
            raise ValueError('Contato indisponível para envio.')
        recipient = store.profile(lid)['email'] or (lead['contact'] if '@' in lead['contact'] else '')
        recipient = email_address(recipient)
        mode = data.get('mode', 'manual')
        if mode == 'ai' and not store.db.execute('SELECT 1 FROM gf_ready WHERE lead_id=?',(lid,)).fetchone() and store.db.execute("SELECT 1 FROM messages WHERE lead_id=? AND provider IN ('Teste web','França IA · teste local') LIMIT 1",(lid,)).fetchone():
            raise ValueError('Este contato foi usado no simulador. Clique em Usar contato na operação real antes de preparar uma resposta da IA.')
        inbound = store.db.execute("SELECT * FROM gf_mail WHERE lead_id=? AND direction='in' ORDER BY created DESC,rowid DESC LIMIT 1", (lid,)).fetchone()
        basis = inbound['id'] if inbound else ''
        pending = store.db.execute("SELECT id FROM gf_mail WHERE lead_id=? AND direction='out' AND status IN ('draft','failed','unknown','sending')", (lid,)).fetchone()
        if pending:
            raise ValueError('Há um envio pendente ou incerto para este contato. Envie, cancele ou reconcilie antes de criar outro.')
        result = {}
        if mode == 'ai':
            if not inbound:
                body = store.config()[lead['origin'].lower()]
            else:
                if store.db.execute("SELECT id FROM gf_mail WHERE based_on=? AND direction='out' AND status='sent'", (basis,)).fetchone():
                    raise ValueError('A França IA já respondeu esta mensagem.')
                result = ai.plan(store, lid, inbound['body'])
                body = result['answer']
                if lead['origin']=='Inbound' and not store.db.execute("SELECT 1 FROM gf_mail WHERE lead_id=? AND direction='out' AND status='sent'", (lid,)).fetchone():
                    body = 'Olá! Sou a assistente virtual do Grupo França. ' + body
        elif mode == 'manual':
            body = str(data.get('body', '')).strip()
        else:
            raise ValueError('Tipo de rascunho inválido.')
        subject = str(data.get('subject', '')).strip() or ('Re: ' + inbound['subject'] if inbound else 'Grupo França · Conversa comercial')
        if not body or len(body) > 16000 or len(subject) > 200 or '\r' in subject or '\n' in subject:
            raise ValueError('Confira o assunto e a mensagem do rascunho.')
        mid = uuid.uuid4().hex
        domain = store.credentials.get('GF_MAIL_FROM', 'grupo@example.invalid').split('@')[-1]
        external = '<' + mid + '@' + domain + '>'
        with store.db:
            store.db.execute('''INSERT INTO gf_mail(id,lead_id,direction,recipient,subject,body,mode,status,external_id,reply_to,based_on,plan,created,updated)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (mid, lid, 'out', recipient, subject, body, mode, 'draft', external,
              inbound['external_id'] if inbound else '', basis, json.dumps(result, ensure_ascii=False), stamp(), stamp()))
        return {'id': mid}

    def sent(self, store, row):
        # Finalize state, message and counters atomically after SMTP acceptance.
        lid = row['lead_id']
        with store.db:
            record = store.db.execute('SELECT applied FROM gf_mail WHERE id=?', (row['id'],)).fetchone()
            if record['applied']:
                return
            result = json.loads(row['plan'])
            current_lead = store.lead(lid)
            latest = store.db.execute("SELECT id FROM gf_mail WHERE lead_id=? AND direction='in' ORDER BY created DESC,rowid DESC LIMIT 1", (lid,)).fetchone()
            if current_lead['blocked'] or (latest['id'] if latest else '') != row['based_on']:
                result = {}
            changes = dict(result.get('changes', {}))
            info = store.profile(lid)
            acquisition = info['source'] or store.lead(lid)['origin']
            def emit(kind):
                store.db.execute('INSERT INTO gf_events(lead_id,kind,mode,acquisition,created) VALUES (?,?,?,?,?)', (lid, kind, 'real', acquisition, stamp()))
            if result.get('cancel'):
                store.db.execute("UPDATE gf_calendar SET operation='cancel',status='pending',updated=? WHERE status<>'local_test' AND meeting_id IN (SELECT id FROM meetings WHERE lead_id=? AND active=1)", (stamp(), lid))
                store.db.execute('UPDATE meetings SET active=0 WHERE lead_id=?', (lid,))
                emit('meeting_cancelled')
            fields = dict(result.get('profile', {}))
            if result.get('qualified'):
                fields['qualified'] = 1
                emit('qualified')
            if not set(fields) <= {'goal','timing','qualified'} or not set(changes) <= {
                    'blocked','paused','phase','followup','offered','proposed','need'}:
                raise ValueError('Plano de resposta contém campos não permitidos.')
            if fields:
                store.db.execute('INSERT OR IGNORE INTO gf_profiles(lead_id) VALUES (?)', (lid,))
                store.db.execute('UPDATE gf_profiles SET ' + ','.join(key + '=?' for key in fields) + ' WHERE lead_id=?', [*fields.values(), lid])
            if row['mode'] == 'manual':
                changes['paused'] = 1
            changes['updated'] = stamp()
            store.db.execute('UPDATE leads SET ' + ','.join(key + '=?' for key in changes) + ' WHERE id=?', [*changes.values(), lid])
            store.db.execute('INSERT INTO messages(lead_id,role,text,created,provider) VALUES (?,?,?,?,?)',
                             (lid, 'human' if row['mode'] == 'manual' else 'assistant', row['body'], stamp(), 'E-mail · aceito pelo SMTP'))
            emit('sent')
            store.db.execute("UPDATE gf_mail SET status='sent',applied=1,error='',updated=? WHERE id=?", (stamp(), row['id']))

    def dispatch(self, store, mid, confirmed):
        if not confirmed:
            raise ValueError('Confirme o destinatário e o conteúdo antes de enviar.')
        row = store.db.execute('SELECT * FROM gf_mail WHERE id=?', (mid,)).fetchone()
        if not row or row['direction'] != 'out':
            raise ValueError('Rascunho não encontrado.')
        row = dict(row)
        if row['status'] == 'sent':
            return {'status': 'sent'}
        if row['status'] not in ('draft', 'failed'):
            raise ValueError('Esse envio precisa ser reconciliado ou já foi cancelado.')
        lead = store.lead(row['lead_id'])
        if lead['blocked'] or (lead['paused'] and row['mode'] == 'ai'):
            raise ValueError('O contato está bloqueado ou a SDR está pausada.')
        current_recipient = store.profile(lead['id'])['email'] or lead['contact']
        if email_address(current_recipient) != row['recipient']:
            raise ValueError('O e-mail do contato mudou. Cancele o rascunho antigo e prepare outro.')
        if not store.credentials.ready('smtp'):
            raise ValueError('Configure o SMTP antes de enviar.')
        latest = store.db.execute("SELECT id FROM gf_mail WHERE lead_id=? AND direction='in' ORDER BY created DESC,rowid DESC LIMIT 1", (lead['id'],)).fetchone()
        if (latest['id'] if latest else '') != row['based_on']:
            raise ValueError('Chegou outra mensagem. Cancele este rascunho e gere uma resposta atualizada.')
        result = json.loads(row['plan'])
        if result.get('reserve'):
            store.reserve(lead['id'], result['reserve'], store.config(), source='real', attendee=row['recipient'])
            result['reserve'] = ''
            row['plan'] = json.dumps(result, ensure_ascii=False)
            with store.db:
                store.db.execute('UPDATE gf_mail SET plan=? WHERE id=?', (row['plan'], mid))
        with store.db:
            store.db.execute("UPDATE gf_mail SET status='sending',error='',updated=? WHERE id=?", (stamp(), mid))
            store.db.execute('INSERT INTO gf_attempts(mail_id,created) VALUES (?,?)',(mid,stamp()))
        status, error = Mail(store.credentials).send(row)
        if status == 'sent':
            self.sent(store, row)
        else:
            with store.db:
                store.db.execute('UPDATE gf_mail SET status=?,error=?,updated=? WHERE id=?', (status, error, stamp(), mid))
        return {'status': status, 'error': error}

    def poll(self, store):
        transport = Mail(store.credentials)
        connection = transport.imap()
        added, ignored, account = 0, 0, transport.account()
        try:
            validity_raw = connection.response('UIDVALIDITY')[1]
            validity = (validity_raw[0] or b'').decode() if validity_raw else ''
            if not validity:
                raise ValueError('O servidor IMAP não informou UIDVALIDITY.')
            cursor = store.db.execute('SELECT * FROM gf_cursors WHERE account=?', (account,)).fetchone()
            status, result = connection.uid('search', None, 'ALL')
            if status != 'OK':
                raise ValueError('Não foi possível consultar a caixa de entrada.')
            all_ids = [int(value) for value in (result[0] or b'').split()]
            if not cursor or cursor['validity'] != validity:
                with store.db:
                    store.db.execute('INSERT OR REPLACE INTO gf_cursors VALUES (?,?,?)', (account, validity, max(all_ids, default=0)))
                return {'added': 0, 'ignored': 0, 'initialized': True, 'reset': bool(cursor)}
            last = cursor['uid']
            for uid in sorted(value for value in all_ids if value > last)[:50]:
                receipt = store.db.execute('SELECT 1 FROM gf_receipts WHERE account=? AND validity=? AND uid=?', (account, validity, uid)).fetchone()
                if not receipt:
                    status, size_data = connection.uid('fetch', str(uid), '(RFC822.SIZE)')
                    raw_size = next((part for part in size_data if isinstance(part, bytes)), b'')
                    match = re.search(rb'RFC822.SIZE (\d+)', raw_size)
                    if status != 'OK' or not match:
                        raise ValueError('Falha ao consultar uma mensagem IMAP. A leitura será retomada na próxima atualização.')
                    if int(match[1]) <= 2_000_000:
                        status, chunks = connection.uid('fetch', str(uid), '(BODY.PEEK[])')
                        raw = next((part[1] for part in chunks if isinstance(part, tuple)), None)
                        if status != 'OK' or raw is None:
                            raise ValueError('Falha ao ler uma mensagem IMAP. Tente novamente.')
                        message = email.message_from_bytes(raw, policy=default)
                        if self.receive(store, message, account, validity, uid):
                            added += 1
                        else:
                            ignored += 1
                    else:
                        ignored += 1
                with store.db:
                    store.db.execute('INSERT OR IGNORE INTO gf_receipts VALUES (?,?,?)', (account, validity, uid))
                    store.db.execute('INSERT OR REPLACE INTO gf_cursors VALUES (?,?,?)', (account, validity, uid))
            return {'added': added, 'ignored': ignored, 'initialized': False, 'remaining': max(0,len([value for value in all_ids if value>last])-50)}
        finally:
            try:
                connection.logout()
            except Exception:
                pass

    def receive(self, store, message, account, validity, uid):
        if message.get('Auto-Submitted', 'no').lower() != 'no':
            return False
        sender_name, address = email.utils.parseaddr(str(message.get('From', '')))
        try:
            address = email_address(address)
        except ValueError:
            return False
        if address == store.credentials.get('GF_MAIL_FROM').lower():
            return False
        external = str(message.get('Message-ID', '')).strip()
        external = external if re.fullmatch(r'<[^<>\s]{1,450}>', external) else '<' + account + '.' + validity + '.' + str(uid) + '@imap.invalid>'
        if store.db.execute('SELECT id FROM gf_mail WHERE external_id=?', (external,)).fetchone():
            return False
        lid = store.duplicate({'email': address})
        if not lid and store.credentials.get('GF_MAIL_NEW_SENDERS', '0') != '1':
            return False
        try:
            body = mail_body(message)
        except (LookupError, UnicodeError, ValueError):
            return False
        if not body:
            return False
        mid = uuid.uuid4().hex
        with store.db:
            if not lid:
                row = store.validate_profile({'name': sender_name or address, 'contact': address, 'origin': 'Inbound', 'source': 'E-mail recebido'})
                lid = store.insert_profile(row)
            store.db.execute('''INSERT INTO gf_mail(id,lead_id,direction,recipient,subject,body,mode,status,external_id,created,updated)
              VALUES (?,?,?,?,?,?,?,?,?,?,?)''', (mid, lid, 'in', address, re.sub(r'[\r\n]+',' ',str(message.get('Subject', 'Sem assunto')))[:200], body, 'received', 'received', external, stamp(), stamp()))
            store.db.execute('INSERT INTO messages(lead_id,role,text,created,provider) VALUES (?,?,?,?,?)', (lid, 'user', body, stamp(), 'E-mail recebido · IMAP'))
            acquisition = store.profile(lid)['source'] or store.lead(lid)['origin']
            store.db.execute('INSERT INTO gf_events(lead_id,kind,mode,acquisition,created) VALUES (?,?,?,?,?)', (lid, 'received', 'real', acquisition, stamp()))
            intent = ai.priority(body)
            store.db.execute('UPDATE leads SET updated=? WHERE id=?', (stamp(), lid))
            if intent == 'stop':
                store.db.execute("UPDATE leads SET blocked=1,paused=1,phase='stopped',followup='' WHERE id=?", (lid,))
                store.db.execute("UPDATE cadence_runs SET status='cancelled' WHERE lead_id=? AND status='active'", (lid,))
                store.db.execute("UPDATE gf_mail SET status='cancelled',error='Contato bloqueado',updated=? WHERE lead_id=? AND status IN ('draft','failed')", (stamp(), lid))
            elif intent == 'human':
                store.db.execute('UPDATE leads SET paused=1 WHERE id=?', (lid,))
        # Reading mail never sends a response. Draft creation and dispatch are explicit.
        return True

    def automatic_tick(self, store):
        """Reply only after the operator enabled the mode; never cold-send a lead list."""
        mode = store.credentials.automation
        if not mode['enabled']:
            return
        mode.update(last_run=stamp(),last_error='')
        result = self.poll(store)
        if result.get('initialized') or result.get('remaining'):
            return
        messages = store.db.execute("""SELECT m.* FROM gf_mail m JOIN leads l ON l.id=m.lead_id
          WHERE m.direction='in' AND l.paused=0 AND l.blocked=0
          AND m.id=(SELECT newest.id FROM gf_mail newest WHERE newest.lead_id=m.lead_id AND newest.direction='in' ORDER BY newest.created DESC,newest.rowid DESC LIMIT 1)
          AND NOT EXISTS (SELECT 1 FROM gf_mail sent WHERE sent.based_on=m.id AND sent.direction='out' AND sent.status='sent')
          AND NOT EXISTS (SELECT 1 FROM gf_mail pending WHERE pending.lead_id=m.lead_id AND pending.direction='out' AND pending.status IN ('draft','failed','unknown','sending'))
          ORDER BY m.created,m.rowid LIMIT 10""").fetchall()
        for message in messages:
            if not mode['enabled']:
                break
            attempted = store.db.execute('SELECT count(*) FROM gf_attempts WHERE substr(created,1,10)=?',(stamp()[:10],)).fetchone()[0]
            if attempted >= mode['limit']:
                mode['last_error'] = 'Limite diário de tentativas de envio atingido. O atendimento automático retoma no próximo dia.'
                break
            try:
                pending = self.draft(store,{'id':message['lead_id'],'mode':'ai'})
                outcome = self.dispatch(store,pending['id'],True)
                if outcome['status'] != 'sent':
                    mode['last_error'] = outcome.get('error') or 'Confira o envio pendente antes de continuar.'
            except ValueError as exc:
                mode['last_error'] = str(exc)
        if mode['enabled'] and mode['calendar'] and not store.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='google_vault'").fetchone():
            synced = store.sync_calendar()
            if synced['errors']:
                mode['last_error'] = ' '.join(synced['errors'])[:1000]

    def worker(self, path, stop):
        while not stop.wait(60):
            if not RUNTIME.automation['enabled'] or not self.lock.acquire(blocking=False):
                continue
            store = None
            try:
                store = GrowthStore(path())
                self.automatic_tick(store)
            except Exception:
                RUNTIME.automation['last_error'] = 'A atualização automática não foi concluída. Confira as conexões e os envios pendentes.'
            finally:
                if store:
                    store.db.close()
                self.lock.release()
