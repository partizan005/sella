from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_media_mutations as media
from bot.fastapi_rate_limit import RateLimitDecision
from bot.fastapi_media_service import MediaMutationError, MediaUploadContext, MediaRegistrationResult, MediaDeleteContext


class Limiter:
    def __init__(self, limited_key=None): self.calls=[]; self.limited_key=limited_key
    async def check(self,key,*,max_calls,window):
        self.calls.append((key,max_calls,window))
        return RateLimitDecision(key==self.limited_key, 17)


def build_app(monkeypatch, limiter=None):
    app=FastAPI()
    monkeypatch.setattr(media,'parse_and_verify_init_data',lambda _raw:('42', None))
    monkeypatch.setattr(media,'resolve_media_seller_sync',lambda _client,_tg,_hint:{'id':'s1','status':'active'})
    media.register_fastapi_media_mutations(
        app,
        supabase_client=object(),
        client_factory=lambda: object(),
        rate_limiter=limiter or Limiter(),
    )
    return TestClient(app)


def jpeg():
    return (b'\xff\xd8\xff\xc0'+(17).to_bytes(2,'big')+b'\x08'+(1200).to_bytes(2,'big')+(900).to_bytes(2,'big')+b'\x03'+b'\x01\x11\x00\x02\x11\x00\x03\x11\x00'+b'\xff\xd9')


def test_upload_rejects_invalid_kind_before_auth(monkeypatch):
    client=build_app(monkeypatch)
    response=client.post('/media/upload',headers={'X-Media-Kind':'bad','X-Telegram-Init-Data':'bad'},files={'file':('x.jpg',jpeg(),'image/jpeg')})
    assert response.status_code==400
    assert response.json()['error']=='Invalid media kind'


def test_upload_uses_seller_scoped_minute_and_hour_limits(monkeypatch):
    limiter=Limiter(limited_key='media-hour:s1'); client=build_app(monkeypatch,limiter)
    response=client.post('/media/upload',headers={'X-Media-Kind':'product_image','X-Telegram-Init-Data':'ok'},files={'file':('x.jpg',jpeg(),'image/jpeg')})
    assert response.status_code==429
    assert limiter.calls==[('media-minute:s1',20,60),('media-hour:s1',120,3600)]


def test_upload_rejects_declared_mime_mismatch(monkeypatch):
    client=build_app(monkeypatch)
    response=client.post('/media/upload',headers={'X-Media-Kind':'product_image','X-Telegram-Init-Data':'ok'},files={'file':('x.png',jpeg(),'image/png')})
    assert response.status_code==415
    assert response.json()['code']=='MEDIA_TYPE_MISMATCH'


def test_upload_success_and_quota_failure_cleanup(monkeypatch):
    client=build_app(monkeypatch)
    ctx=MediaUploadContext('s1','42','seller','audit','product_image')
    monkeypatch.setattr(media,'prepare_media_upload_sync',lambda *_a:ctx)
    monkeypatch.setattr(media,'build_media_object_path',lambda *_a:('products','sellers/s1/product-images/x.jpg'))
    uploaded=[]; removed=[]
    async def upload(*args,**kwargs): uploaded.append(args)
    async def remove(*args,**kwargs): removed.append(args)
    monkeypatch.setattr(media,'upload_storage_object',upload)
    monkeypatch.setattr(media,'remove_storage_object',remove)
    monkeypatch.setattr(media,'register_media_asset_sync',lambda *_a:MediaRegistrationResult('asset-1'))
    response=client.post('/media/upload',headers={'X-Media-Kind':'product_image','X-Telegram-Init-Data':'ok'},files={'file':('x.jpg',jpeg(),'image/jpeg')})
    assert response.status_code==200
    assert response.json()['asset_id']=='asset-1'
    assert uploaded and not removed

    def quota(*_a): raise MediaMutationError(413,'Seller storage limit reached',code='MEDIA_TOTAL_LIMIT')
    monkeypatch.setattr(media,'register_media_asset_sync',quota)
    response=client.post('/media/upload',headers={'X-Media-Kind':'product_image','X-Telegram-Init-Data':'ok'},files={'file':('x.jpg',jpeg(),'image/jpeg')})
    assert response.status_code==413
    assert response.json()['code']=='MEDIA_TOTAL_LIMIT'
    assert removed


def test_delete_runs_authority_storage_and_registry_finalize(monkeypatch):
    client=build_app(monkeypatch)
    ctx=MediaDeleteContext('s1','42','seller','audit','products','sellers/s1/product-images/a.jpg','entity')
    monkeypatch.setattr(media,'prepare_media_delete_sync',lambda *_a:ctx)
    removed=[]; finalized=[]
    async def remove(*args,**kwargs): removed.append(args)
    monkeypatch.setattr(media,'remove_storage_object',remove)
    monkeypatch.setattr(media,'finalize_media_delete_sync',lambda *_a:finalized.append(True))
    response=client.post('/media/delete',json={'init_data':'ok','seller_id':'forged','url':'https://x'})
    assert response.status_code==200
    assert removed and finalized


def test_upload_rejects_fake_jpeg_even_when_declared_mime_is_correct(monkeypatch):
    client=build_app(monkeypatch)
    response=client.post(
        '/media/upload',
        headers={'X-Media-Kind':'product_image','X-Telegram-Init-Data':'ok'},
        files={'file':('x.jpg',b'not-a-jpeg','image/jpeg')},
    )
    assert response.status_code==400
    assert 'JPEG 900×1200' in response.json()['error']


def test_upload_rejects_more_than_one_multipart_part(monkeypatch):
    client=build_app(monkeypatch)
    response=client.post(
        '/media/upload',
        headers={'X-Media-Kind':'product_image','X-Telegram-Init-Data':'ok'},
        files=[
            ('file',('x.jpg',jpeg(),'image/jpeg')),
            ('extra',('x.txt',b'extra','text/plain')),
        ],
    )
    assert response.status_code==400
    assert response.json()['error']=='Only one file part is allowed'


def test_delete_uses_seller_scoped_rate_limit(monkeypatch):
    limiter=Limiter(limited_key='media-delete:s1'); client=build_app(monkeypatch,limiter)
    response=client.post('/media/delete',json={'init_data':'ok','seller_id':'forged','url':'https://x'})
    assert response.status_code==429
    assert limiter.calls==[('media-delete:s1',30,60)]


def test_product_video_upload_is_rejected_before_multipart_or_storage(monkeypatch):
    limiter=Limiter()
    client=build_app(monkeypatch,limiter)
    multipart_reads=[]

    async def unexpected_read(*_args, **_kwargs):
        multipart_reads.append(True)
        raise AssertionError('video upload must be rejected before multipart parsing')

    monkeypatch.setattr(media,'_read_single_multipart_file',unexpected_read)
    response=client.post(
        '/media/upload',
        headers={'X-Media-Kind':'product_video','X-Telegram-Init-Data':'ok'},
        files={'file':('x.mp4',b'legacy-video-content','video/mp4')},
    )

    assert response.status_code==410
    assert response.json()['code']=='PRODUCT_VIDEO_UPLOAD_DISABLED'
    assert not multipart_reads
    assert not limiter.calls
