"""
Device version publish-state toggle functionality unit tests.
Test scope:
  - version_toggle_publish_view toggle behavior
  - Transaction rollback (data consistency)
  - Permission validation
  - Input validation
  - latest_published_version_view endpoint
"""

import json

from django.test import TestCase, RequestFactory

from apps.auth_app.backends import AdminUser
from apps.device_app.models import DeviceVersion
from apps.device_app.views import (
    latest_published_version_view,
    version_toggle_publish_view,
)


# ============================================================
# Helpers: build mocked admin requests
# ============================================================


def _make_admin_request(method, path, data=None, content_type='application/json'):
    """Build a request carrying admin authentication info."""
    factory = RequestFactory()
    body = json.dumps(data) if data is not None else None
    request = getattr(factory, method)(path, body, content_type=content_type)
    request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)
    return request


def _make_public_request(method, path, data=None, content_type='application/json'):
    """Build a public request without authentication."""
    factory = RequestFactory()
    body = json.dumps(data) if data is not None else None
    request = getattr(factory, method)(path, body, content_type=content_type)
    return request


# ============================================================
# Test cases
# ============================================================


class VersionTogglePublishTest(TestCase):
    """Version publish-state toggle tests."""

    def setUp(self):
        """Create test data before each test case."""
        self.version = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/firmware/v1.0.0.bin',
            release_notes='Initial version',
            is_active=True,
            is_published=False,  # Not published by default
        )
        self.version_id = self.version.id

    # ===== Basic toggle behavior =====

    def test_publish_version(self):
        """Test toggling a version from 'unpublished' to 'published'."""
        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, self.version_id)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['message'], 'Version published')

        # Verify the database is updated
        self.version.refresh_from_db()
        self.assertTrue(self.version.is_published)

    def test_unpublish_version(self):
        """Test toggling a version from 'published' back to 'unpublished'."""
        # First set to published
        self.version.is_published = True
        self.version.save()

        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': False,
        })
        response = version_toggle_publish_view(request, self.version_id)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['message'], 'Version unpublished')

        # Verify the database is updated
        self.version.refresh_from_db()
        self.assertFalse(self.version.is_published)

    def test_toggle_multiple_times(self):
        """Test multiple state toggles, verify state consistency."""
        states = [True, False, True, False]
        for expected in states:
            request = _make_admin_request(
                'put',
                f'/api/device-versions/{self.version_id}/toggle-publish/',
                {'is_published': expected},
            )
            response = version_toggle_publish_view(request, self.version_id)
            self.assertEqual(response.status_code, 200)
            self.version.refresh_from_db()
            self.assertEqual(self.version.is_published, expected)

    # ===== Input validation =====

    def test_toggle_without_admin(self):
        """Test that non-admin requests should return a permission error."""
        request = _make_public_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, self.version_id)
        # Note: require_admin decorator returns 403
        self.assertIn(response.status_code, [302, 403])

    def test_toggle_nonexistent_version(self):
        """Test toggling a non-existent version should return 404."""
        request = _make_admin_request('put', '/api/device-versions/99999/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, 99999)
        self.assertEqual(response.status_code, 404)
        data = json.loads(response.content)
        self.assertEqual(data['message'], 'Version does not exist')

    def test_toggle_without_body(self):
        """Test that a request without a body should return 400."""
        factory = RequestFactory()
        request = factory.put(f'/api/device-versions/{self.version_id}/toggle-publish/', content_type='application/json')
        request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)
        response = version_toggle_publish_view(request, self.version_id)
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.content)
        self.assertIn('format', data['message'])

    def test_toggle_with_invalid_type(self):
        """Test that is_published being non-boolean should return 400."""
        for invalid_value in ['true', 1, 'yes', None, '']:
            body = json.dumps({'is_published': invalid_value}) if invalid_value is not None else '{}'
            factory = RequestFactory()
            request = factory.put(
                f'/api/device-versions/{self.version_id}/toggle-publish/',
                body,
                content_type='application/json',
            )
            request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)

            # For None (empty dict) case
            if invalid_value is None:
                request = factory.put(
                    f'/api/device-versions/{self.version_id}/toggle-publish/',
                    json.dumps({}),
                    content_type='application/json',
                )
                request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)

            response = version_toggle_publish_view(request, self.version_id)
            self.assertEqual(response.status_code, 400)
            data = json.loads(response.content)
            self.assertIn('boolean', data['message'])

    # ===== Data consistency =====

    def test_publish_does_not_affect_other_fields(self):
        """Test that publishing state toggle does not affect other fields."""
        original_version = self.version.version
        original_url = self.version.release_url
        original_notes = self.version.release_notes
        original_active = self.version.is_active

        # Toggle publish state
        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        version_toggle_publish_view(request, self.version_id)
        self.version.refresh_from_db()

        # Verify other fields remain unchanged
        self.assertEqual(self.version.version, original_version)
        self.assertEqual(self.version.release_url, original_url)
        self.assertEqual(self.version.release_notes, original_notes)
        self.assertEqual(self.version.is_active, original_active)

    def test_response_contains_serialized_data(self):
        """Test that the response contains the serialized version data."""
        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, self.version_id)
        data = json.loads(response.content)

        self.assertIn('data', data)
        self.assertEqual(data['data']['id'], self.version_id)
        self.assertEqual(data['data']['version'], '1.0.0')
        self.assertTrue(data['data']['is_published'])


class LatestPublishedVersionTest(TestCase):
    """Latest published version query endpoint tests."""

    def setUp(self):
        """Create test data."""
        # Create multiple versions, some published
        self.v1 = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
            is_published=False,  # Not published
        )
        self.v2 = DeviceVersion.objects.create(
            version='1.1.0',
            release_url='https://example.com/fw/v1.1.0.bin',
            is_published=True,  # Published
        )
        self.v3 = DeviceVersion.objects.create(
            version='2.0.0',
            release_url='https://example.com/fw/v2.0.0.bin',
            is_published=True,  # Published (the latest)
        )

    def test_get_latest_published(self):
        """Test getting the latest published version."""
        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['data']['version'], '2.0.0')  # The latest published version
        self.assertTrue(data['data']['is_published'])

    def test_no_published_version(self):
        """Test that None is returned when there is no published version."""
        # Set all versions to unpublished
        DeviceVersion.objects.all().update(is_published=False)

        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertIsNone(data['data'])
        self.assertEqual(data['message'], 'No published version yet')

    def test_public_access_no_auth_required(self):
        """Test that this endpoint is accessible without authentication."""
        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        self.assertEqual(response.status_code, 200)

    def test_only_published_versions_returned(self):
        """Test that unpublished versions do not appear in the result."""
        DeviceVersion.objects.all().delete()
        # Create only one unpublished version
        DeviceVersion.objects.create(
            version='3.0.0',
            release_url='https://example.com/fw/v3.0.0.bin',
            is_published=False,
        )

        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        data = json.loads(response.content)

        self.assertIsNone(data['data'])


class DeviceVersionModelTest(TestCase):
    """DeviceVersion model tests."""

    def test_default_is_published_is_false(self):
        """Test that the default is_published for a new version is False."""
        version = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
        )
        self.assertFalse(version.is_published)

    def test_string_representation(self):
        """Test __str__ method."""
        version = DeviceVersion(version='1.0.0')
        self.assertEqual(str(version), 'v1.0.0')

    def test_unique_version_constraint(self):
        """Test version number uniqueness constraint."""
        DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
        )
        with self.assertRaises(Exception):
            DeviceVersion.objects.create(
                version='1.0.0',  # Duplicate version number
                release_url='https://example.com/fw/v1.0.0-duplicate.bin',
            )
