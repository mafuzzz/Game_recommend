from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from rest_framework.response import Response
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from rest_framework.authtoken.models import Token
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from home.models import UserPreference

class RegisterView(APIView):
    permission_classes = [AllowAny]  # 注册界面允许公开访问

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return Response({"status": 400, "message": "用户名和密码不能为空"}, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(username=username).exists():
            return Response({"status": 400, "message": "用户名已存在"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User(username=username)
            user.set_password(password)  # 使用加密的密码
            user.save()
            return Response({"status": 200, "message": "注册成功"}, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({"status": 400, "message": f"注册失败：{e}"}, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = [AllowAny]  # 登录界面允许公开访问

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return Response({"status": 400, "message": "用户名和密码不能为空"}, status=status.HTTP_400_BAD_REQUEST)

        user = authenticate(username=username, password=password)
        if user is not None:
            token, created = Token.objects.get_or_create(user=user)
            return Response({
                "status": 200,
                "message": "登录成功",
                "data": {
                    "username": user.username,
                    "token": token.key
                }
            }, status=status.HTTP_200_OK)
        else:
            return Response({"status": 400, "message": "用户名或密码错误"}, status=status.HTTP_400_BAD_REQUEST)


class UserPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        返回前端期望的标签与开发商映射，并附带用户当前已保存的偏好（若存在）。
        """
        types = [
            {"type_id": 1, "type_name": "冒险"},
            {"type_id": 2, "type_name": "动作"},
            {"type_id": 3, "type_name": "动作冒险"},
            {"type_id": 4, "type_name": "即时战略"},
            {"type_id": 5, "type_name": "卡牌"},
            {"type_id": 6, "type_name": "大型多人在线"},
            {"type_id": 7, "type_name": "射击"},
            {"type_id": 8, "type_name": "文字冒险"},
            {"type_id": 9, "type_name": "格斗"},
            {"type_id": 10, "type_name": "模拟"},
            {"type_id": 11, "type_name": "益智"},
            {"type_id": 12, "type_name": "第一人称射击"},
            {"type_id": 13, "type_name": "策略"},
            {"type_id": 14, "type_name": "其他"},
        ]
        developers = [
            {"id": 1, "name": "UbisoftMontrealStudios"},
            {"id": 2, "name": "RockstarGames"},
            {"id": 3, "name": "SquareEnix"},
            {"id": 4, "name": "Nintendo"},
            {"id": 5, "name": "Sega"},
            {"id": 6, "name": "Capcom"},
            {"id": 7, "name": "KonamiCorporation"},
            {"id": 8, "name": "CDProjektREDSp.zo.o."},
            {"id": 9, "name": "ParadoxInteractiveAB"},
        ]
        existing = None
        try:
            pref = UserPreference.objects.filter(user=request.user).first()
            if pref:
                existing = {"game_types": pref.game_types, "developers": pref.developers}
        except Exception:
            existing = None
        return Response({"status": 200, "types": types, "developers": developers, "existing": existing}, status=status.HTTP_200_OK)

    def post(self, request):
        """
        保存用户选择的 game_types 与 developers。
        """
        game_types = request.data.get('game_types', [])
        developers = request.data.get('developers', [])
        pref, _ = UserPreference.objects.update_or_create(
            user=request.user,
            defaults={
                'game_types': game_types,
                'developers': developers
            }
        )
        return Response({"status": 200, "message": "偏好已保存", "data": {"game_types": pref.game_types, "developers": pref.developers}}, status=status.HTTP_200_OK)
