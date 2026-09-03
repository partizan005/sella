from types import SimpleNamespace

import pytest

import bot.fastapi_media_service as svc


class Query:
    def __init__(self, table, op=None, payload=None):
        self.table = table; self.op = op; self.payload = payload; self.filters=[]
    def select(self, *_a, **_k): self.op='select'; return self
    def update(self, payload): self.op='update'; self.payload=payload; return self
    def eq(self, key, value): self.filters.append((key, str(value))); return self
    def limit(self, _n): return self
    def execute(self): return self.table.execute(self)

class Table:
    def __init__(self, rows=None): self.rows=list(rows or []); self.updates=[]
    def query(self): return Query(self)
    def execute(self, query):
        rows=self.rows
        for key,value in query.filters:
            rows=[r for r in rows if str(r.get(key))==value]
        if query.op=='select': return SimpleNamespace(data=[dict(r) for r in rows])
        if query.op=='update':
            self.updates.append((dict(query.payload), list(query.filters)))
            for r in rows: r.update(query.payload)
            return SimpleNamespace(data=[dict(r) for r in rows])
        raise AssertionError(query.op)

class RPC:
    def __init__(self, client, name, payload): self.client=client; self.name=name; self.payload=payload
    def execute(self):
        self.client.rpc_calls.append((self.name, self.payload))
        return SimpleNamespace(data=self.client.rpc_results.get(self.name, {'ok': True, 'asset_id': 'asset-1'}))

class Client:
    def __init__(self, media_rows=None, sellers=None, products=None):
        self.tables={
            'media_assets': Table(media_rows),
            'sellers': Table(sellers),
            'products': Table(products),
        }
        self.rpc_calls=[]; self.rpc_results={}
    def table(self, name): return self.tables[name].query()
    def rpc(self, name, payload): return RPC(self, name, payload)


def install_authority(monkeypatch, seller, audit='audit-1'):
    calls=[]
    def resolve(_client, telegram_id, requested):
        calls.append((str(telegram_id), requested)); return seller, 1
    monkeypatch.setattr(svc, 'resolve_seller_for_user_sync', resolve)
    monkeypatch.setattr(svc, 'append_audit_event_sync', lambda _client, **kw: audit)
    return calls


def test_prepare_upload_rechecks_seller_and_requires_active_except_logo(monkeypatch):
    client=Client(); calls=install_authority(monkeypatch, {'id':'s1','status':'pending'})
    with pytest.raises(svc.MediaMutationError) as error:
        svc.prepare_media_upload_sync(client,'42','forged','product_image',100,{'sha256':'a'*64},'1.2.3.4')
    assert error.value.status == 403
    assert calls == [('42','forged')]

    ctx=svc.prepare_media_upload_sync(client,'42','forged','shop_logo',100,{'sha256':'a'*64},'1.2.3.4')
    assert ctx.seller_id == 's1'


def test_prepare_upload_fails_closed_when_required_audit_unavailable(monkeypatch):
    client=Client(); install_authority(monkeypatch, {'id':'s1','status':'active'}, audit=None)
    with pytest.raises(svc.MediaMutationError) as error:
        svc.prepare_media_upload_sync(client,'42',None,'product_image',100,{'sha256':'a'*64},None)
    assert error.value.status == 503
    assert error.value.code == 'AUDIT_UNAVAILABLE'


def test_prepare_upload_preserves_daily_and_total_quota_precheck(monkeypatch):
    rows=[{'seller_id':'s1','size_bytes':250*1024*1024,'created_at':'2099-01-01T00:00:00+00:00','deleted_at':None}]
    client=Client(media_rows=rows); install_authority(monkeypatch, {'id':'s1','status':'active'})
    monkeypatch.setattr(svc, '_utc_now', lambda: __import__('datetime').datetime(2099,1,1,12,tzinfo=__import__('datetime').timezone.utc))
    with pytest.raises(svc.MediaMutationError) as error:
        svc.prepare_media_upload_sync(client,'42',None,'product_image',1,{'sha256':'a'*64},None)
    assert error.value.status == 413
    assert 'Daily' in error.value.message


def test_register_media_asset_uses_atomic_quota_rpc_and_maps_limit(monkeypatch):
    client=Client(); install_authority(monkeypatch, {'id':'s1','status':'active'})
    ctx=svc.MediaUploadContext('s1','42','seller','audit-1','product_image')
    client.rpc_results['dz_register_media_asset']={'ok':False,'code':'MEDIA_TOTAL_LIMIT'}
    with pytest.raises(svc.MediaMutationError) as error:
        svc.register_media_asset_sync(client,ctx,'products','sellers/s1/product-images/x.jpg',100,{
            'mime_type':'image/jpeg','sha256':'a'*64,'width':900,'height':1200,'duration_seconds':None,
        },None)
    assert error.value.status == 413
    name,payload=client.rpc_calls[-1]
    assert name == 'dz_register_media_asset'
    assert payload['p_seller_id']=='s1'
    assert payload['p_daily_limit_bytes']==250*1024*1024
    assert payload['p_total_limit_bytes']==1024*1024*1024


def test_prepare_delete_rejects_foreign_or_referenced_media(monkeypatch):
    client=Client(
        sellers=[{'id':'s1','logo':'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/shop-logos/logo.png'}],
        products=[{'seller_id':'s1','photo':'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/a.jpg','photos':[],'video_url':None}],
    )
    install_authority(monkeypatch, {'id':'s1','status':'active'})
    foreign='https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s2/product-images/a.jpg'
    with pytest.raises(svc.MediaMutationError) as error:
        svc.prepare_media_delete_sync(client,'42',None,foreign,None)
    assert error.value.status == 400

    used='https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/a.jpg'
    with pytest.raises(svc.MediaMutationError) as error:
        svc.prepare_media_delete_sync(client,'42',None,used,None)
    assert error.value.status == 409


def test_finalize_delete_marks_registry_deleted(monkeypatch):
    client=Client(media_rows=[{'seller_id':'s1','bucket':'products','object_path':'sellers/s1/product-images/a.jpg','deleted_at':None}])
    monkeypatch.setattr(svc, 'append_audit_event_sync', lambda _client, **kw: 'ok')
    ctx=svc.MediaDeleteContext('s1','42','seller','audit-1','products','sellers/s1/product-images/a.jpg','entity')
    svc.finalize_media_delete_sync(client,ctx,None)
    assert client.tables['media_assets'].updates
    assert client.tables['media_assets'].rows[0]['deleted_at'] is not None


def test_register_media_asset_rechecks_seller_authority_immediately_before_rpc(monkeypatch):
    client=Client(); calls=[]
    def resolve(_client, telegram_id, requested):
        calls.append((telegram_id, requested)); return None, 0
    monkeypatch.setattr(svc, 'resolve_seller_for_user_sync', resolve)
    monkeypatch.setattr(svc, 'append_audit_event_sync', lambda _client, **kw: 'audit')
    ctx=svc.MediaUploadContext('s1','42','seller','audit-1','product_image')
    with pytest.raises(svc.MediaMutationError) as error:
        svc.register_media_asset_sync(client,ctx,'products','sellers/s1/product-images/x.jpg',100,{
            'mime_type':'image/jpeg','sha256':'a'*64,'width':900,'height':1200,'duration_seconds':None,
        },None)
    assert error.value.status == 403
    assert calls == [('42','s1')]
    assert not client.rpc_calls


def test_prepare_upload_rejects_new_product_video_before_quota_or_audit(monkeypatch):
    client=Client()
    calls=install_authority(monkeypatch, {'id':'s1','status':'active'})

    with pytest.raises(svc.MediaMutationError) as error:
        svc.prepare_media_upload_sync(
            client,
            '42',
            's1',
            'product_video',
            1024,
            {'mime_type':'video/mp4','duration_seconds':3},
            None,
        )

    assert error.value.status == 410
    assert error.value.code == 'PRODUCT_VIDEO_UPLOAD_DISABLED'
    assert calls == [('42','s1')]
    assert not client.rpc_calls
