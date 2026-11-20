
from apps.authorization.permissions import HasCompanyPermission


class CanManageCompany(HasCompanyPermission):
    """
    Only company members with company.settings.update
    can modify company details.
    """

    message = "You do not have permission to update company settings."

    permission_codename = "company.settings.update"
