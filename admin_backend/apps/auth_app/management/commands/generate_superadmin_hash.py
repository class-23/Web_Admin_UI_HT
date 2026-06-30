import bcrypt
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '生成超级管理员密码的 bcrypt 哈希'

    def add_arguments(self, parser):
        parser.add_argument('--password', type=str, required=True)

    def handle(self, *args, **options):
        password = options['password']
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        self.stdout.write(f'bcrypt 哈希: {hashed}')
        self.stdout.write(
            '请将上述哈希值添加到 settings.py 的 SUPER_ADMINS 字典中'
        )
