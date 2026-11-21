from django.urls import reverse

from .models import Department, Employee, LoginInfo


class TrackerFixtures:
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.records = Department.objects.create(dept_name="Records")
        cls.finance = Department.objects.create(dept_name="Finance")
        cls.author = cls.make_employee("author", cls.records)
        cls.reviewer = cls.make_employee("reviewer", cls.finance)
        cls.colleague = cls.make_employee("colleague", cls.finance)
        cls.admin = LoginInfo.objects.create(
            username="admin@example.test", usertype="admin", password="test-password",
        )

    @staticmethod
    def make_employee(name, department):
        email = f"{name}@example.test"
        account = LoginInfo.objects.create(username=email, usertype="employee", password="test-password")
        return Employee.objects.create(
            log=account, empid=name.upper(), name=name.title(), email=email,
            contactno="12345", designation="Clerk", department=department, address="Office",
        )

    def sign_in(self, employee=None):
        account = employee.log if employee else self.admin
        route = "userlogin" if employee else "adminlogin"
        self.client.post(reverse(route), {"username": account.username, "password": "test-password"})
