"""鉴权工具模块"""
from functools import wraps
from flask import request, jsonify, current_app
import logging
from models import User
from extensions import db

logger = logging.getLogger(__name__)

def require_user_key(f):
    """装饰器：要求提供有效的user_key"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 从请求参数或JSON中获取user_key
        user_key = request.args.get('user_key') or (request.json and request.json.get('user_key'))
        
        logger.debug(f"[AUTH] Validating user_key for {request.path}")
        
        if not user_key:
            logger.warning(f"[AUTH] Missing user_key in request to {request.path}")
            return jsonify({
                'success': False,
                'error': 'Missing user_key parameter'
            }), 400
        
        # 验证user_key是否存在
        user = User.query.filter_by(user_key=user_key).first()
        if not user:
            masked_key = user_key[:8] + '...' if len(user_key) > 8 else user_key
            logger.warning(f"[AUTH] Invalid user_key attempted: {masked_key} for {request.path}")
            return jsonify({
                'success': False,
                'error': 'Invalid user_key'
            }), 401
        
        logger.info(f"[AUTH] User authenticated: user_id={user.id}, is_admin={user.is_admin}, path={request.path}")
        
        # 将用户信息添加到kwargs中，供视图函数使用
        kwargs['current_user'] = user
        kwargs['user_key'] = user_key
        
        return f(*args, **kwargs)
    return decorated_function

def require_admin(f):
    """装饰器：要求管理员权限"""
    @wraps(f)
    @require_user_key
    def decorated_function(*args, **kwargs):
        current_user = kwargs.get('current_user')
        
        if not current_user or not current_user.is_admin:
            logger.warning(f"[AUTH] Admin access denied for user_id={current_user.id if current_user else 'None'} on {request.path}")
            return jsonify({
                'success': False,
                'error': 'Admin access required'
            }), 403
        
        logger.info(f"[AUTH] Admin access granted: user_id={current_user.id} for {request.path}")
        return f(*args, **kwargs)
    return decorated_function

def get_user_by_key(user_key):
    """根据user_key获取用户"""
    if not user_key:
        return None
    return User.query.filter_by(user_key=user_key).first()

def validate_user_key(user_key):
    """验证user_key是否有效"""
    if not user_key:
        return False, None
    user = User.query.filter_by(user_key=user_key).first()
    if not user:
        return False, None
    return True, user
