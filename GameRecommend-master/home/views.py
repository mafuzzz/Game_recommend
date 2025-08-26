from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from home.models import Games  # 引入自定义模型
from home.models import GameComment
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from home.models import Games, GameComment
from django.contrib.auth.models import User
from django.http import Http404
from rest_framework import status
from django.conf import settings
import os
import pickle
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from .models import UserPreference, UserInteraction, Games
class HomeView(APIView):
    permission_classes = [IsAuthenticated]  # 仅允许经过认证的用户访问

    def get(self, request, page: int = 1):
        # 支持分页与标签筛选：/home/<page>/?tag=xxx
        try:
            page_size = 50
            if page is None or page < 1:
                page = 1
            tag = request.GET.get('tag')
            query = request.GET.get('q')  # 模糊搜索游戏名

            qs = Games.objects.all()
            if tag and tag != '全部':
                qs = qs.filter(tags__contains=[tag])
            if query:
                qs = qs.filter(game_name__icontains=query)

            total = qs.count()
            offset = (page - 1) * page_size
            items = list(qs.values('game_id','game_name','game_platform','game_rating','game_cover','developer','tags')[offset:offset+page_size])

            return Response({
                "status": 200,
                "message": "成功",
                "data": items,
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "has_more": offset + len(items) < total
                }
            })
        except Exception as e:
            return Response({"status": 500, "message": str(e)}, status=500)



class DetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, game_id):
        # 查询游戏详情信息
        try:
            # 记录浏览行为
            try:
                user = request.user
                game_obj = Games.objects.filter(game_id=game_id).first()
                if user and game_obj:
                    UserInteraction.objects.create(user=user, game=game_obj, action=UserInteraction.ACTION_VIEW)
            except Exception:
                pass
            game_details = Games.objects.filter(game_id=game_id).values(
                'game_id', 'game_name', 'game_platform', 'game_rating', 'game_description', 'game_cover'
            ).first()
            if not game_details:
                return Response({"status": 404, "message": "Game not found"}, status=404)

            comments = GameComment.objects.filter(game_id=game_id).values(
                'user_id', 'user__username', 'comment', 'is_recommended', 'timestamp'
            )

            new_comments = [
                {
                    'user_id': comment['user_id'],
                    'username': comment['user__username'],
                    'comment': comment['comment'],
                    'is_recommended': comment['is_recommended'],
                    'timestamp': comment['timestamp']
                }
                for comment in comments
            ]
            #user__username 表示跨表查询


            # 构造返回数据
            response_data = {
                "game_details": game_details,
                "comments": list(new_comments)
            }
            return Response({"status": 200, "data": response_data}, status=200)

        except Exception as e:
            return Response({"status": 500, "message": str(e)}, status=500)

    def post(self, request,game_id):
        """
        增加用户评论
        """
        user = request.user  # 获取当前登录用户
        comment_text = request.POST.get("comment")
        is_recommended = request.POST.get("is_recommended")
        print(comment_text)
        print(is_recommended)
        print(user)
        if not game_id or not comment_text or is_recommended is None:
            return Response({"status": 400, "message": "Missing required fields"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            game = Games.objects.get(game_id=game_id)
        except Games.DoesNotExist:
            return Response({"status": 404, "message": "Game not found"}, status=status.HTTP_404_NOT_FOUND)

        # 检查用户是否已经对该游戏评论
        if GameComment.objects.filter(user=user, game=game).exists():
            return Response({"status": 400, "message": "You have already commented on this game"},
                            status=status.HTTP_400_BAD_REQUEST)

        # 创建评论
        comment = GameComment.objects.create(
            user=user,
            game=game,
            comment=comment_text,
            is_recommended=is_recommended
        )

        return Response({
            "status": 201,
            "message": "Comment added successfully",
            "data": {
                "comment_id": comment.id,
                "comment": comment.comment,
                "is_recommended": comment.is_recommended
            }
        }, status=status.HTTP_201_CREATED)

    def put(self, request,game_id):#用于更新资源
        """
        修改过往评论
        """
        user = request.user  # 获取当前登录用户
        comment_text = request.POST.get("comment")
        is_recommended = request.POST.get("is_recommended")

        if not game_id or not comment_text or is_recommended is None:
            return Response({"status": 400, "message": "Missing required fields"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            game = Games.objects.get(game_id=game_id)
        except Games.DoesNotExist:
            return Response({"status": 404, "message": "Game not found"}, status=status.HTTP_404_NOT_FOUND)

        # 检查评论是否存在
        try:
            comment = GameComment.objects.get(user=user, game=game)
        except GameComment.DoesNotExist:
            return Response({"status": 404, "message": "Comment not found"}, status=status.HTTP_404_NOT_FOUND)

        # 修改评论内容
        comment.comment = comment_text
        comment.is_recommended = is_recommended
        comment.save()

        return Response({
            "status": 200,
            "message": "Comment updated successfully",
            "data": {
                "comment_id": comment.id,
                "comment": comment.comment,
                "is_recommended": comment.is_recommended
            }
        }, status=status.HTTP_200_OK)


class RecommendView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, page: int = 1):
        """
        基于已放置在服务器上的离线产物进行简易推荐：
        - 优先使用用户在 /userpreference/ 提交的标签/开发商构造查询（如果有）。
        - 否则回退为按评分排序分页。
        产物目录默认位于 BASE_DIR/ml_artifacts，可通过环境变量 ML_ARTIFACTS_DIR 覆盖。
        """
        try:
            page_size = 50
            if page is None or page < 1:
                page = 1
            offset = (page - 1) * page_size

            artifacts_dir = os.environ.get('ML_ARTIFACTS_DIR') or os.path.join(settings.BASE_DIR, 'home', 'ml_artifacts')
            game_vectors_path = os.path.join(artifacts_dir, 'game_vectors.pkl')
            tag_encoder_path = os.path.join(artifacts_dir, 'tag_encoder.pkl')
            developer_encoder_path = os.path.join(artifacts_dir, 'developer_encoder.pkl')
            cluster_centers_csv = os.path.join(artifacts_dir, 'cluster_centers.csv')
            user_clusters_csv = os.path.join(artifacts_dir, 'user_clusters.csv')
            user_ratings_csv = os.path.join(artifacts_dir, 'user_ratings.csv')
            model_path = os.path.join(artifacts_dir, 'model.pkl')

            # 载入必要工件
            with open(game_vectors_path, 'rb') as f:
                game_vectors = pickle.load(f)
            # 编码器在此版本中用于偏好→向量的扩展，如需要可加载
            # with open(tag_encoder_path, 'rb') as f:
            #     tag_encoder = pickle.load(f)
            # with open(developer_encoder_path, 'rb') as f:
            #     developer_encoder = pickle.load(f)

            # 用户偏好（简单信号）：增加相应游戏的分数
            pref = UserPreference.objects.filter(user=request.user).first()

            # 浏览/点赞信号：近期互动提升权重
            interactions = list(UserInteraction.objects.filter(user=request.user).order_by('-timestamp')[:200])

            # 基础相似度：此处简化为对所有游戏向量与一个“偏好向量”的相似度。若你需要，可用 model.pkl 产生用户向量替代。
            # 构造偏好向量：仅基于交互提升某些游戏的得分（无 encoder 情况下的简单实现）
            game_ids = list(game_vectors.keys())
            game_matrix = np.array([game_vectors[g] for g in game_ids])
            # 用零向量代表冷启动，再叠加交互的“锚”游戏向量
            user_anchor = np.zeros_like(game_matrix[0])
            for it in interactions:
                gv = game_vectors.get(it.game.game_id)
                if gv is not None:
                    weight = 1.0 if it.action == UserInteraction.ACTION_VIEW else 2.0
                    user_anchor = user_anchor + weight * gv
            # 防止全零
            if not np.any(user_anchor):
                user_anchor = np.mean(game_matrix, axis=0)

            sims = cosine_similarity(user_anchor.reshape(1, -1), game_matrix)[0]

            # 聚类信号：使用预先计算的簇中心与用户锚点的相似度，对同簇的游戏加分（这里简化为对高相似度的游戏轻度提升）
            combined_scores = sims.copy()

            # 偏好简单加权（如保存了具体的 type/developer id，可在此进行更精细的权重调整）
            if pref:
                combined_scores = combined_scores + 0.05 * sims  # 轻度放大

            # 将分数与游戏 id 关联并排序
            ranked = sorted(zip(game_ids, combined_scores), key=lambda x: x[1], reverse=True)
            ranked_ids = [gid for gid, _ in ranked]

            # 分页
            page_ids = ranked_ids[offset:offset + page_size]
            # 补充基础信息
            base = {g['game_id']: g for g in Games.objects.filter(game_id__in=page_ids).values('game_id', 'game_name', 'game_platform', 'game_rating', 'game_cover','developer','tags')}
            data = []
            for gid in page_ids:
                g = base.get(gid)
                if g:
                    data.append({
                        'game_id': g['game_id'],
                        'game_name': g['game_name'],
                        'game_platform': g['game_platform'],
                        'game_rating': g['game_rating'],
                        'game_cover': g['game_cover'],
                        'developer': g.get('developer',''),
                        'tags': g.get('tags',[])
                    })

            return Response({"status": 200, "message": "成功", "data": data}, status=200)
        except Exception as e:
            return Response({"status": 500, "message": str(e)}, status=500)