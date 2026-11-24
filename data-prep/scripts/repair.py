"""修复已装载旧生成版本中依赖09点退货、却在08点发出的调拨，保留CDC。"""
import hashlib
import json
import datetime as dt
from database import Clients
from fixtures import Mutations, commit
from generate import utc
from warehouse import json_value


def inventory_time(work, profile, batch):
    if profile != 'full' or batch != 'full-transfer-time-fix-v1':
        raise ValueError('此迁移仅用于本次未发布full旧生成版本的指定批次')
    if (work / 'delivery/v1/manifest.json').exists():
        raise ValueError('不得修改已发布版本')
    directory = work / '.run/full/fixtures'
    directory.mkdir(parents=True, exist_ok=True)
    sealed = directory / (batch + '-source.json')
    clients = Clients(work, profile)
    try:
        m = Mutations(clients, batch)
        if sealed.exists():
            content = json.loads(sealed.read_text())
        else:
            sql = """WITH ev AS (SELECT location_id,batch_id,as_of::timestamp at time zone 'Asia/Shanghai' ts,0 seq,quantity delta FROM inventory.opening UNION ALL SELECT location_id,batch_id,occurred_at,id,quantity_delta FROM inventory.movement), running AS (SELECT *,sum(delta) OVER(PARTITION BY location_id,batch_id ORDER BY ts,seq ROWS UNBOUNDED PRECEDING) q FROM ev) SELECT mv.* FROM running r JOIN inventory.movement mv ON mv.id=r.seq WHERE r.q<0 ORDER BY mv.id"""
            bad = m.query('postgres', sql)
            roots = [r for r in bad if r['kind'] == 'transfer_out']
            keys = {(r['location_id'], r['batch_id'], r['business_date']) for r in roots}
            if len(bad) != 240 or len(roots) != 239 or any(r['kind'] not in ('transfer_out', 'return_in') or (r['location_id'], r['batch_id'], r['business_date']) not in keys for r in bad):
                raise ValueError('实际异常与已定位的240处提前调拨不符，停止自动修复')
            transfers = set()
            for line in m.query('postgres', 'SELECT transfer_id FROM inventory.transfer_line WHERE id=ANY(%s)', ([row['transfer_line_id'] for row in roots],)):
                transfers.add(line['transfer_id'])
            lines = m.query('postgres', 'SELECT * FROM inventory.transfer_line WHERE transfer_id=ANY(%s) ORDER BY id', (sorted(transfers),))
            movements = m.query('postgres', 'SELECT * FROM inventory.movement WHERE transfer_line_id=ANY(%s) ORDER BY id', ([line['id'] for line in lines],))
            for transfer in sorted(transfers):
                doc = m.query('postgres', 'SELECT * FROM inventory.transfer WHERE id=%s', (transfer,))[0]
                day = doc['sent_at'].astimezone(dt.timezone(dt.timedelta(hours=8))).date()
                m.update('postgres', 'inventory.transfer', transfer, {'sent_at': utc(day, 9)})
                for line in (line for line in lines if line['transfer_id'] == transfer):
                    m.update('postgres', 'inventory.transfer_line', line['id'], {'received_at': utc(day, 10)})
                    for movement in (movement for movement in movements if movement['transfer_line_id'] == line['id']):
                        if movement['kind'] not in ('transfer_out', 'transfer_in'):
                            raise ValueError('调拨行含未知流水类型')
                        m.update('postgres', 'inventory.movement', movement['id'], {'occurred_at': utc(day, 9 if movement['kind'] == 'transfer_out' else 10)})
            content = {'case': 'inventory-time-repair', 'batch': batch, 'negative_events': len(bad), 'transfers': len(transfers), 'operations': m.operations,
                       'reason': '09点检验回库先于09点调拨发出、10点接收、11点销售出库；同时间以事件id稳定排序。数量和金额不变，原始生成分块及原版本封存保持不变。'}
            from prep import write_json
            # 日期与Decimal先作标准JSON序列化，随后原子封存。
            write_json(sealed, json.loads(json.dumps(content, ensure_ascii=False, default=json_value)))
        checksum = hashlib.sha256(sealed.read_bytes()).hexdigest()
        completed = commit(clients, content['operations'], batch, checksum)
    except Exception:
        clients.pg.rollback()
        clients.my.rollback()
        raise
    finally:
        clients.close()
    result = {k: v for k, v in content.items() if k != 'operations'}
    result.update(status='COMMITTED', operations=len(content['operations']), sources=completed, sealed_sha256=checksum)
    from prep import write_json
    write_json(directory / (batch + '.json'), result)
    write_json(work / 'reports/full/inventory-time-repair.json', result)
    return result
