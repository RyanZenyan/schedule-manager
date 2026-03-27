# 图片接口数据不更新排查指南

## 问题现象
更新了数据库的数据，但通过 `/api/schedules/image` 接口获取到的图片显示的日程信息没有变化。

## 可能原因分析

### 1. **SQLite 数据库文件锁定问题** ⚠️ 最常见

**原因：**
- 如果直接修改 `schedules.db` 文件（如使用 sqlite3 命令行），而 Flask 应用正在运行
- SQLite 使用文件级锁，应用持有的数据库连接可能不会看到外部直接修改的数据
- SQLAlchemy 可能缓存了旧的数据库连接

**验证方法：**
```bash
# 1. 检查是否有进程正在使用数据库
lsof data/schedules.db

# 2. 查看应用日志，确认查询到的记录数量
# 在 routes.py:408 行有日志输出：Found {len(all_schedules)} base schedules
```

**解决方案：**
- **方案A**：重启 Flask 应用（推荐）
  ```bash
  # 如果使用 Docker
  docker-compose restart
  
  # 如果直接运行
  # 停止应用后重新启动
  ```

- **方案B**：通过应用的 API 更新数据，而不是直接修改数据库文件

### 2. **浏览器/客户端缓存问题**

**原因：**
- 浏览器缓存了图片响应
- HTTP 响应头可能设置了缓存策略

**验证方法：**
- 使用开发者工具查看网络请求
- 检查响应头中是否有 `Cache-Control` 或 `ETag`
- 尝试强制刷新（Ctrl+F5 或 Cmd+Shift+R）
- 使用无痕模式访问接口

**解决方案：**
- 添加时间戳参数：`/api/schedules/image?user_key=xxx&_t=1234567890`
- 在响应头中禁用缓存（需要在代码中添加）

### 3. **user_key 不匹配**

**原因：**
- 更新的数据属于不同的 `user_key`
- 查询时使用的 `user_key` 和更新的数据不一致

**验证方法：**
```sql
-- 查看数据库中所有日程及其 user_key
sqlite3 data/schedules.db "SELECT id, user_key, title, start_time FROM schedules;"

-- 查看所有用户
sqlite3 data/schedules.db "SELECT id, user_key, is_admin FROM users;"
```

**排查步骤：**
1. 确认更新数据时使用的 `user_key`
2. 确认调用图片接口时使用的 `user_key`
3. 检查两者是否一致

### 4. **日期范围问题**

**原因：**
- 图片生成接口默认显示从今天开始的 7 天
- 如果更新的日程不在这个日期范围内，图片中不会显示

**验证方法：**
```bash
# 查看图片接口日志
# routes.py:401-402 行显示日期范围
start_date = date.today()
end_date = start_date + timedelta(days=days-1)

# 检查更新的日程的 start_time 是否在日期范围内
```

**排查步骤：**
1. 确认更新的日程的 `start_time` 日期
2. 确认当前日期
3. 确认日程是否在 "今天 + 7天" 范围内

### 5. **周期性日程（recurrence）问题**

**原因：**
- 日程设置了周期性规则，但 `get_recurrence_dates()` 方法可能没有正确计算今天的实例
- 重复规则数据格式可能不正确

**验证方法：**
```bash
# 查看日志中的 recurrence_dates 计算
# routes.py:413 行会调用 get_recurrence_dates()
# 检查日志中 "Generated {total_occurrences} schedule occurrences" 的值
```

**排查步骤：**
1. 检查日程的 `recurrence_type` 字段
2. 检查 `recurrence_data` 字段的 JSON 格式
3. 验证 `get_recurrence_dates()` 方法是否正确计算

### 6. **数据库事务未提交**

**原因：**
- 如果通过代码更新数据，可能忘记调用 `db.session.commit()`
- 事务可能被回滚了

**验证方法：**
```python
# 在更新代码后检查
with app.app_context():
    schedules = Schedule.query.all()
    print(f"查询到的日程数: {len(schedules)}")
```

### 7. **SQLAlchemy 会话过期**

**原因：**
- 在长时间运行的会话中，SQLAlchemy 可能缓存了查询结果
- 需要显式刷新会话

**验证方法：**
```python
# 在查询前刷新会话
db.session.expire_all()
schedules = Schedule.query.filter_by(user_key=user_key).all()
```

## 快速排查清单

### Step 1: 检查数据是否真的更新了
```bash
# 直接查询数据库
sqlite3 data/schedules.db "SELECT COUNT(*) FROM schedules;"
sqlite3 data/schedules.db "SELECT id, title, user_key FROM schedules ORDER BY updated_at DESC LIMIT 5;"
```

### Step 2: 检查应用日志
```bash
# 查看图片生成接口的日志
# 关注这些日志：
# - [IMAGE_GENERATE] Found {len(all_schedules)} base schedules
# - [IMAGE_GENERATE] Generated {total_occurrences} schedule occurrences
```

### Step 3: 检查 user_key
```bash
# 1. 查看接口调用时使用的 user_key
# 2. 查看数据库中数据的 user_key
# 3. 确认两者一致
```

### Step 4: 检查日期范围
```bash
# 1. 查看更新数据的 start_time
# 2. 确认是否在 "今天到7天后" 的范围内
```

### Step 5: 尝试重启应用
```bash
# 如果以上都正常，重启应用可能是最快的解决方案
docker-compose restart
# 或
# 停止并重新启动 Flask 应用
```

## 推荐的调试方法

### 方法1: 添加调试日志
在 `routes.py` 的图片生成接口中添加更详细的日志：

```python
# 在第405行之后添加
all_schedules = query.all()
logger.info(f"[DEBUG] Query result: {len(all_schedules)} schedules found")
for s in all_schedules:
    logger.info(f"[DEBUG] Schedule ID={s.id}, title={s.title}, updated_at={s.updated_at}")
```

### 方法2: 直接测试数据库查询
```python
# 创建测试脚本
from app import app, db
from models import Schedule

with app.app_context():
    # 刷新所有会话
    db.session.expire_all()
    
    # 查询所有日程
    schedules = Schedule.query.all()
    print(f"找到 {len(schedules)} 条日程")
    for s in schedules:
        print(f"ID: {s.id}, Title: {s.title}, Updated: {s.updated_at}")
```

### 方法3: 使用 API 查询验证
```bash
# 使用 GET /api/schedules 接口验证数据
curl "http://localhost:5001/api/schedules?user_key=YOUR_USER_KEY&date=2024-01-15"

# 对比数据库直接查询的结果
```

## 最常见的解决方案

**90% 的情况是：直接修改了数据库文件，但应用没有重启**

**立即尝试：**
1. 重启 Flask 应用（Docker 或直接运行）
2. 清除浏览器缓存并重新访问接口
3. 确认使用正确的 user_key

如果问题仍然存在，请按照上面的排查清单逐步检查。
