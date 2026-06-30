"""
signing.py 单元测试（Phase 3）。

覆盖：
  - 正常签发 / 校验
  - 过期 / 篡改签名 / 篡改 client_id
  - 空 client_id → '-'
  - 缺失 key 配置
"""

from django.test import SimpleTestCase, override_settings

from apps.expert_app import signing


@override_settings(EXPERT_DOWNLOAD_SIGN_KEY='unit-test-key-32-bytes-1234567890', EXPERT_DOWNLOAD_TTL_SECONDS=600)
class SigningTests(SimpleTestCase):
    def test_sign_and_verify_round_trip(self):
        sig = signing.sign_download_payload(
            slug='fullstack-architect', version='1.0.0',
            client_id='client-abc', now_unix=1_700_000_000,
        )
        self.assertTrue(sig.signature)
        self.assertEqual(sig.expires_at, 1_700_000_000 + 600)
        self.assertEqual(sig.client_id, 'client-abc')
        self.assertTrue(signing.verify_download_signature(
            slug='fullstack-architect', version='1.0.0',
            client_id='client-abc', expires_unix=sig.expires_at,
            signature=sig.signature, now_unix=1_700_000_000,
        ))

    def test_empty_client_id_replaced_with_dash(self):
        sig = signing.sign_download_payload(
            slug='s', version='v', client_id='', now_unix=100,
        )
        self.assertEqual(sig.client_id, '-')
        self.assertTrue(signing.verify_download_signature(
            slug='s', version='v', client_id='',
            expires_unix=sig.expires_at, signature=sig.signature, now_unix=100,
        ))

    def test_expired_rejected(self):
        sig = signing.sign_download_payload(
            slug='s', version='v', client_id='c',
            now_unix=1000, ttl_seconds=10,
        )
        self.assertFalse(signing.verify_download_signature(
            slug='s', version='v', client_id='c',
            expires_unix=sig.expires_at, signature=sig.signature,
            now_unix=sig.expires_at + 1,
        ))

    def test_tampered_signature_rejected(self):
        sig = signing.sign_download_payload(
            slug='s', version='v', client_id='c', now_unix=1000, ttl_seconds=10,
        )
        bad = sig.signature[:-1] + ('A' if sig.signature[-1] != 'A' else 'B')
        self.assertFalse(signing.verify_download_signature(
            slug='s', version='v', client_id='c',
            expires_unix=sig.expires_at, signature=bad, now_unix=1000,
        ))

    def test_different_client_id_rejected(self):
        sig = signing.sign_download_payload(
            slug='s', version='v', client_id='alice', now_unix=1000, ttl_seconds=10,
        )
        self.assertFalse(signing.verify_download_signature(
            slug='s', version='v', client_id='mallory',
            expires_unix=sig.expires_at, signature=sig.signature, now_unix=1000,
        ))

    def test_different_slug_rejected(self):
        sig = signing.sign_download_payload(
            slug='s1', version='v', client_id='c', now_unix=1000, ttl_seconds=10,
        )
        self.assertFalse(signing.verify_download_signature(
            slug='s2', version='v', client_id='c',
            expires_unix=sig.expires_at, signature=sig.signature, now_unix=1000,
        ))

    @override_settings(EXPERT_DOWNLOAD_SIGN_KEY='')
    def test_missing_key_raises(self):
        with self.assertRaises(ValueError):
            signing.sign_download_payload(slug='s', version='v', now_unix=0)

    def test_build_signed_query_shape(self):
        q = signing.build_signed_query(slug='s', version='v', client_id='cid')
        self.assertEqual(set(q.keys()), {'hmac', 'hmac_exp', 'client_id'})
        self.assertEqual(q['client_id'], 'cid')
        self.assertTrue(q['hmac'])
