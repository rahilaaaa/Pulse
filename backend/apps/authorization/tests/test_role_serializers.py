
from django.test import TestCase
from rest_framework.exceptions import ValidationError

from apps.authorization.models import CompanyRole
from apps.authorization.serializers import CreateCompanyRoleSerializer
from apps.companies.models import Company


class CreateCompanyRoleSerializerTests(TestCase):

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Company",
        )

    def get_serializer(self, data):
        return CreateCompanyRoleSerializer(
            data=data,
            context={"company": self.company},
        )

    def test_creates_custom_role(self):
        serializer = self.get_serializer({
            "name": "HR Manager",
            "description": "Manages HR operations",
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)

        role = serializer.save()

        self.assertEqual(role.company, self.company)
        self.assertEqual(role.name, "HR Manager")
        self.assertEqual(role.slug, "hr-manager")
        self.assertFalse(role.is_system)
        self.assertFalse(role.is_protected)

    def test_rejects_duplicate_role_slug(self):
        CompanyRole.objects.create(
            company=self.company,
            name="HR Manager",
            slug="hr-manager",
        )

        serializer = self.get_serializer({
            "name": "HR Manager",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("name", serializer.errors)

    def test_rejects_invalid_role_name(self):
        serializer = self.get_serializer({
            "name": "!!!",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("name", serializer.errors)

    def test_requires_company_context(self):
        serializer = CreateCompanyRoleSerializer(
            data={"name": "HR Manager"},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("name", serializer.errors)
