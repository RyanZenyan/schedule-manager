from datetime import datetime, date, timedelta
from extensions import db
import json
import uuid

class User(db.Model):
    """用户模型"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    user_key = db.Column(db.String(36), unique=True, nullable=False, index=True)  # UUID格式
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        """转换为字典格式"""
        return {
            'id': self.id,
            'user_key': self.user_key,
            'is_admin': self.is_admin,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    @staticmethod
    def generate_user_key():
        """生成新的UUID作为user_key"""
        return str(uuid.uuid4())

class Schedule(db.Model):
    __tablename__ = 'schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    user_key = db.Column(db.String(36), nullable=False, index=True)  # 用户标识，用于数据归属
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    notes = db.Column(db.Text)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    
    # 周期性设置
    recurrence_type = db.Column(db.String(20), default='none')
    recurrence_data = db.Column(db.Text)
    
    # 事件类型
    event_type = db.Column(db.String(30), default='general')
    
    # 系统字段
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        """转换为字典格式"""
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'notes': self.notes,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'recurrence_type': self.recurrence_type,
            'recurrence_data': json.loads(self.recurrence_data) if self.recurrence_data else {},
            'event_type': self.event_type,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def get_recurrence_dates(self, start_date, end_date):
        """获取在指定日期范围内的重复日程日期
        
        支持的 recurrence_type：
        - none: 不重复
        - daily: 每天
        - weekly: 每周，recurrence_data = {"weekdays": [0-6]}
        - monthly: 每月固定日期，recurrence_data = {"day": 1-31}
        - yearly: 每年同一日期
        - interval_days: 每 N 天一次，recurrence_data = {"interval_days": N}
        - interval_months: 每 N 个月一次，recurrence_data = {"interval_months": N, "day": 1-31}
        """
        dates = []
        
        if not self.start_time:
            return dates
        
        current = self.start_time
        
        if self.recurrence_type == 'none':
            if start_date <= current.date() <= end_date:
                dates.append(current)
                
        elif self.recurrence_type == 'daily':
            while current.date() <= end_date:
                if start_date <= current.date():
                    dates.append(current)
                # 增加一天
                current = current + timedelta(days=1)
                
        elif self.recurrence_type == 'weekly':
            # 解析每周的星期几
            recurrence_data = json.loads(self.recurrence_data) if self.recurrence_data else {}
            weekdays = recurrence_data.get('weekdays', [current.weekday()])
            
            current_date = current.date()
            while current_date <= end_date:
                if start_date <= current_date and current_date.weekday() in weekdays:
                    dates.append(datetime.combine(current_date, current.time()))
                current_date += timedelta(days=1)
                
        elif self.recurrence_type == 'monthly':
            # 每月的第几天
            recurrence_data = json.loads(self.recurrence_data) if self.recurrence_data else {}
            day_of_month = recurrence_data.get('day', current.day)
            
            temp_date = current
            while temp_date.date() <= end_date:
                try:
                    # 创建新的日期，保持原时间
                    new_date = temp_date.replace(day=min(day_of_month, 28))
                    # 处理2月等特殊情况
                    while new_date.day != day_of_month:
                        new_date = new_date.replace(day=day_of_month)
                    
                    if start_date <= new_date.date() <= end_date:
                        dates.append(new_date)
                except ValueError:
                    # 如果日期无效（如2月30日），跳过
                    pass
                
                # 下一个月
                if temp_date.month == 12:
                    temp_date = temp_date.replace(year=temp_date.year + 1, month=1)
                else:
                    temp_date = temp_date.replace(month=temp_date.month + 1)
                    
        elif self.recurrence_type == 'yearly':
            # 每年的某月某日
            temp_date = current
            while temp_date.date() <= end_date:
                if start_date <= temp_date.date() <= end_date:
                    dates.append(temp_date)
                temp_date = temp_date.replace(year=temp_date.year + 1)
        
        elif self.recurrence_type == 'interval_days':
            # 每 N 天一次
            recurrence_data = json.loads(self.recurrence_data) if self.recurrence_data else {}
            interval_days = int(recurrence_data.get('interval_days', 1))
            if interval_days < 1:
                interval_days = 1
            
            while current.date() <= end_date:
                if start_date <= current.date():
                    dates.append(current)
                current = current + timedelta(days=interval_days)
        
        elif self.recurrence_type == 'interval_months':
            # 每 N 个月一次，固定在某一天
            recurrence_data = json.loads(self.recurrence_data) if self.recurrence_data else {}
            interval_months = int(recurrence_data.get('interval_months', 1))
            if interval_months < 1:
                interval_months = 1
            day_of_month = recurrence_data.get('day', current.day)
            
            temp_date = current
            while temp_date.date() <= end_date:
                try:
                    # 先限制到 28 号以内，避免直接越界
                    new_date = temp_date.replace(day=min(day_of_month, 28))
                    # 再尝试调整到目标日期（如 30、31 号）
                    while new_date.day != day_of_month:
                        new_date = new_date.replace(day=day_of_month)
                    
                    if start_date <= new_date.date() <= end_date:
                        dates.append(new_date)
                except ValueError:
                    # 如果该月没有对应的日期（如 2 月 30 日），则跳过
                    pass
                
                # 前进 N 个月
                month_index = temp_date.month - 1 + interval_months
                year = temp_date.year + month_index // 12
                month = month_index % 12 + 1
                temp_date = temp_date.replace(year=year, month=month)
        
        return dates

class RecurrenceRule:
    """周期性规则类"""
    
    @staticmethod
    def create_weekly_rule(weekdays):
        """创建每周重复规则"""
        return {'weekdays': weekdays}  # 0=周一, 6=周日
    
    @staticmethod
    def create_monthly_rule(day_of_month):
        """创建每月重复规则"""
        return {'day': day_of_month}
    
    @staticmethod
    def create_yearly_rule(month, day):
        """创建每年重复规则"""
        return {'month': month, 'day': day}

    @staticmethod
    def create_interval_days_rule(interval_days):
        """创建每 N 天重复规则，如每 90 天一次"""
        return {'interval_days': int(interval_days)}
    
    @staticmethod
    def create_interval_months_rule(interval_months, day_of_month):
        """创建每 N 个月重复规则，如每 2 个月一次"""
        return {
            'interval_months': int(interval_months),
            'day': int(day_of_month)
        }