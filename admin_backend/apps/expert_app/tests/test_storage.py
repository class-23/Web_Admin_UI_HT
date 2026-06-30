"""
Storage 适配器测试（Phase 3）。

覆盖：
  - LocalStorage：URL 签发、PUT/GET、删除、签名校验、过期
  - OssStorage：sign_url 调用约定（mock oss2）
"""

import io
import tempfile
import time
import zipfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase, override_settings

from apps.expert_app.storage.local import LocalStorage
from apps.expert_app.storage.base import ObjectNotFound, SignatureError, StorageError


class LocalStorageTests(SimpleTestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix='expert-storage-test-'))
        self.storage = LocalStorage(root_dir=self.tmp, sign_key='test-key')

    def test_put_get_delete_round_trip(self):
        key = 'expert-packages/slug/1.0.0/expert-package.zip'
        self.storage.put_object(key, b'hello-world')
        self.assertEqual(self.storage.get_object_bytes(key), b'hello-world')
        head = self.storage.head_object(key)
        self.assertEqual(head['size'], len(b'hello-world'))
        self.storage.delete_object(key)
        with self.assertRaises(ObjectNotFound):
            self.storage.get_object_bytes(key)

    def test_generate_upload_url_then_real_put(self):
        key = 'expert-packages/slug/1.0.0/expert-package.zip'
        signed = self.storage.generate_upload_url(key, ttl_seconds=60)
        self.assertEqual(signed.method, 'PUT')
        self.assertIn('sig=', signed.url)
        # 直接走签发的"URL"路径 → 等价于 verify_signature + put_object
        from urllib.parse import parse_qs, urlparse
        q = parse_qs(urlparse(signed.url).query)
        self.storage.verify_signature('PUT', key, int(q['expires'][0]), q['sig'][0])
        self.storage.put_object(key, b'zip-bytes')
        self.assertTrue(self.storage._abs_path(key).exists())

    def test_signature_rejects_tampering(self):
        key = 'k'
        signed = self.storage.generate_upload_url(key, ttl_seconds=60)
        from urllib.parse import parse_qs, urlparse
        q = parse_qs(urlparse(signed.url).query)
        with self.assertRaises(SignatureError):
            self.storage.verify_signature('PUT', key, int(q['expires'][0]), 'bad-sig')

    def test_signature_rejects_expired(self):
        key = 'k'
        signed = self.storage.generate_upload_url(key, ttl_seconds=1)
        from urllib.parse import parse_qs, urlparse
        q = parse_qs(urlparse(signed.url).query)
        time.sleep(2)
        with self.assertRaises(SignatureError):
            self.storage.verify_signature('PUT', key, int(q['expires'][0]), q['sig'][0])

    def test_path_traversal_rejected(self):
        with self.assertRaises(StorageError):
            self.storage._abs_path('../etc/passwd')

    def test_delete_missing_is_idempotent(self):
        # 不存在时 delete 不抛
        self.storage.delete_object('not-exists')


class OssStorageContractTests(SimpleTestCase):
    """Mock oss2 SDK，验证 OssStorage 调用约定。"""

    @override_settings(OSS_ACCESS_KEY_ID='aid', OSS_ACCESS_KEY_SECRET='ase',
                       OSS_ENDPOINT='https://oss-cn-hangzhou.aliyuncs.com',
                       OSS_BUCKET='my-bucket', OSS_CDN_DOMAIN='')
    def test_upload_url_calls_sign_url_put(self):
        from apps.expert_app.storage.oss import OssStorage
        with mock.patch('oss2.Auth') as auth_mock, \
             mock.patch('oss2.Bucket') as bucket_mock:
            bucket_instance = mock.Mock()
            bucket_instance.sign_url.return_value = 'https://oss.example.com/k?Signature=abc'
            bucket_mock.return_value = bucket_instance
            oss = OssStorage(
                access_key_id='aid', access_key_secret='ase',
                endpoint='https://oss-cn-hangzhou.aliyuncs.com',
                bucket_name='my-bucket', cdn_domain='',
            )
            signed = oss.generate_upload_url('expert-packages/s/1.0.0/x.zip', ttl_seconds=60)
            bucket_instance.sign_url.assert_called_once()
            method, key, _ = bucket_instance.sign_url.call_args[0][:3]
            self.assertEqual(method, 'PUT')
            self.assertEqual(key, 'expert-packages/s/1.0.0/x.zip')
            self.assertEqual(signed.method, 'PUT')
            self.assertIn('Content-Type', signed.headers)

    @override_settings(OSS_ACCESS_KEY_ID='aid', OSS_ACCESS_KEY_SECRET='ase',
                       OSS_ENDPOINT='https://oss-cn-hangzhou.aliyuncs.com',
                       OSS_BUCKET='my-bucket', OSS_CDN_DOMAIN='cdn.example.com')
    def test_download_url_uses_cdn_domain(self):
        from apps.expert_app.storage.oss import OssStorage
        with mock.patch('oss2.Auth'), mock.patch('oss2.Bucket') as bucket_mock:
            bucket_instance = mock.Mock()
            bucket_instance.sign_url.return_value = (
                'https://my-bucket.oss-cn-hangzhou.aliyuncs.com/k?Signature=abc'
            )
            bucket_mock.return_value = bucket_instance
            oss = OssStorage('aid', 'ase', 'https://oss-cn-hangzhou.aliyuncs.com', 'my-bucket',
                             cdn_domain='cdn.example.com')
            signed = oss.generate_download_url('expert-packages/s/1.0.0/x.zip', ttl_seconds=60)
            self.assertIn('cdn.example.com', signed.url)
            self.assertNotIn('my-bucket.oss-cn-hangzhou.aliyuncs.com', signed.url)

    def test_get_object_bytes_propagates_oss_errors(self):
        from apps.expert_app.storage.oss import OssStorage
        with mock.patch('oss2.Auth'), mock.patch('oss2.Bucket') as bucket_mock:
            bucket_instance = mock.Mock()
            bucket_instance.head_object.side_effect = Exception('boom')
            bucket_mock.return_value = bucket_instance
            oss = OssStorage('aid', 'ase', 'https://x', 'b')
            with self.assertRaises(StorageError):
                oss.head_object('k')
