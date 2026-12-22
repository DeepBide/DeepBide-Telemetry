"""Configuration only. No file or process operations."""
import json
import uuid
TEMPLATE = {'context_renewal_0_1': False, 'game_id': 'cyberpunk-2077', 'game_version': '2.5', 'heartbeat_interval_seconds': 2.0, 'host': '127.0.0.1', 'inventory_current_0_1': False, 'inventory_delta_poll_seconds': 2.0, 'journal_verification_0_1': False, 'native_budget_fence_0_1': False, 'ncpd_poi_nearby_0_2': False, 'native_candidate_25': False, 'native_product_handoff_0_1': False, 'native_product_witness_0_2': False, 'native_product_witness_0_3': False, 'native_product_witness_0_4': False, 'native_candidate_profile': 'baseline', 'poll_interval_seconds': 0.5, 'port': 20770, 'reconnect_interval_seconds': 5.0, 'run_id': 'replace-with-a-logical-run-uuid', 'schema_version': '0.03', 'target_live_contract_0_1': False, 'target_renewal_seconds': None, 'user_id': 'replace-with-a-persistent-local-uuid', 'source_utc_fractional_0_1': False, 'world_time_0_1': False}
ON = 'native_candidate_25'
PROFILE = 'native_candidate_profile'
RENEW = 'progression_renewal_0_1'
CHAIN = ['native_product_handoff_0_1'] + ['native_product_witness_0_'+str(i) for i in range(2,5)]
FLAGS = dict(zip(CHAIN, ['--native-handoff','--native-witness','--native-witness-03','--native-witness-04']))
FLAGS.update(inventory_current_0_1='--inventory-current', ncpd_poi_nearby_0_2='--ncpd-nearby')
BOOL = {k for k,v in TEMPLATE.items() if type(v) is bool} | {RENEW}
REQUIRED = {'schema_version','game_id','game_version','host','port','user_id','run_id'}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def parse(raw):
    def pairs(items):
        d = dict(items)
        check(len(d)==len(items), 'Clave duplicada')
        return d

    def invalid(_):
        raise ValueError('Número no válido')

    check(len(raw)<=65536, 'Archivo mayor de 64 KiB')
    c = json.loads(raw.decode('utf-8-sig'),object_pairs_hook=pairs,parse_constant=invalid)
    validate(c)
    return c


def validate(c):
    check(type(c) is dict and REQUIRED <= c.keys(), 'Faltan datos de conexión o identidad')
    check(not (c.keys()-TEMPLATE.keys()-{RENEW}), 'Extensión desconocida. Conservar archivo sin convertir')
    for key in BOOL & c.keys():
        check(type(c[key]) is bool, 'Se requiere un booleano en '+key)
    check(c['host']=='127.0.0.1' and type(c['port']) is int and 1<=c['port']<=65535, 'Conexión local no válida')
    check(c['game_id']=='cyberpunk-2077' and c['game_version'] in ('2.5','2.51')
          and c['schema_version']=='0.03', 'Juego o esquema no compatible')
    for k in ('user_id','run_id'):
        if not c.get(ON) and c[k]==TEMPLATE[k]:
            continue
        check(type(c[k]) is str and str(uuid.UUID(c[k]))==c[k], 'UUID no válido en '+k)
    for k in c:
        if k.endswith('_seconds') and not (k=='target_renewal_seconds' and c[k] is None):
            check(type(c[k]) in (float,int) and 0.1<=c[k]<=300, 'Intervalo no válido en '+k)
    check(c.get(PROFILE,'baseline') in ('expanded','baseline'), 'Perfil no compatible')
    if not c.get(ON):
        check(not any(c.get(k) for k in BOOL), 'Extensiones en plantilla desactivada. Revisión manual')
        return
    half = c.get('poll_interval_seconds',0.5)==0.5
    context = c.get('context_renewal_0_1')
    fence = c.get('native_budget_fence_0_1')
    check(not context or (half and c.get(PROFILE)=='expanded'), 'Contexto incompatible')
    check(not fence or context, 'Falta renovación de contexto')
    check(not c.get('inventory_current_0_1') or (half and c.get('inventory_delta_poll_seconds',2)==2), 'Intervalo de inventario')
    check(not c.get('ncpd_poi_nearby_0_2') or context, 'NCPD requiere contexto')
    check(not c.get('world_time_0_1') or half, 'Intervalo de reloj')
    check(not c.get('target_live_contract_0_1') or c.get('target_renewal_seconds'), 'Falta intervalo de objetivo')
    prior = fence and c.get('source_utc_fractional_0_1')
    for k in CHAIN:
        check(not c.get(k) or prior, 'Dependencia ausente en '+k)
        prior = c.get(k)
    check(not c.get(RENEW) or (prior and c['game_version']=='2.51'), 'Renovación incompatible')


def plan(mode, port=None):
    check(mode=='base','Only base initialization is supported')
    c=dict(TEMPLATE,game_version='2.51',user_id=str(uuid.uuid4()),run_id=str(uuid.uuid4()),
           port=20770 if port is None else port)
    c[ON]=True
    c[PROFILE]='baseline'
    validate(c)
    return c

def options(c):
    validate(c)
    if not c.get(ON):
        return []
    args = ['--game-version',c['game_version'],'--port',str(c['port'])]
    heartbeat = c.get('heartbeat_interval_seconds',2)
    if heartbeat>=10:
        args += ['--idle-timeout',str(heartbeat*2)]
    return args+[v for k,v in FLAGS.items() if c.get(k)]


