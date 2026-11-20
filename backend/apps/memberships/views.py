
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authorization.access import get_company_permissions
from apps.memberships.models import CompanyMembership
from apps.memberships.permissions.company_access import HasActiveCompany
from apps.memberships.serializers import CompanyMembershipSerializer


class MyCompaniesView(ListAPIView):
    serializer_class = CompanyMembershipSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            CompanyMembership.objects
            .filter(
                user=self.request.user,
                status=CompanyMembership.Status.ACTIVE,
            )
            .select_related("company")
            .order_by("company__name")
        )


class CompanyContextView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        permissions = get_company_permissions(
            user=request.user,
            company=request.company,
        )

        return Response({
            "company": {
                "id": request.company.id,
                "name": request.company.name,
            },
            "membership": {
                "id": request.company_membership.id,
                "role": request.company_membership.role,
            },
            "permissions": sorted(permissions),
        })
