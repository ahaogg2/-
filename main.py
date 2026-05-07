import json
import os
import time
from flask import Flask, request, jsonify, render_template_string, session

app = Flask(__name__)
app.secret_key = 'wechat_v8_super_secret'

# --- 云端绝对路径配置 (保证在 PythonAnywhere 完美运行) ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_USERS = os.path.join(BASE_DIR, 'users_v8.json')
DB_MSGS = os.path.join(BASE_DIR, 'messages_v8.json')
DB_INVITES = os.path.join(BASE_DIR, 'invites_v8.json') # 邀请码数据库

def init_db():
    for db in [DB_USERS, DB_MSGS]:
        if not os.path.exists(db):
            with open(db, 'w', encoding='utf-8') as f:
                json.dump({} if db == DB_USERS else [], f)
                
    if not os.path.exists(DB_INVITES):
        with open(DB_INVITES, 'w', encoding='utf-8') as f:
            # 预设几个邀请码，你以后可以手动进这个文件添加
            json.dump(["VIP888", "VIP999", "666666"], f)

def get_db(db_name):
    with open(db_name, 'r', encoding='utf-8') as f:
        data = json.load(f)
        if db_name == DB_USERS:
            for user in data:
                if 'requests' not in data[user]: data[user]['requests'] = []
                if 'favorites' not in data[user]: data[user]['favorites'] = []
        return data

def save_db(db_name, data):
    with open(db_name, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

init_db()

# ==========================================
# 前端 HTML (针对手机触控区域进行增高优化)
# ==========================================
HTML_V8 = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>WeChat (邀请版)</title>
    <style>
        body { font-family: -apple-system, sans-serif; margin: 0; background-color: #ededed; color: #333; user-select: none; }
        .page { display: none; height: 100vh; flex-direction: column; overflow: hidden; }
        .active { display: flex; }
        .header { background: #f7f7f7; padding: 15px; text-align: center; font-weight: bold; font-size: 18px; border-bottom: 1px solid #ddd; position:relative;}
        
        /* 登录注册页 */
        #auth-page { align-items: center; justify-content: center; background: #fff; }
        .auth-box { width: 85%; max-width: 400px; text-align: center; }
        .auth-box input { width: 100%; padding: 15px; margin: 10px 0; border: 1px solid #ddd; border-radius: 8px; font-size: 16px; background: #f9f9f9; box-sizing: border-box;}
        .auth-box button { width: 100%; padding: 15px; background: #07c160; color: white; border: none; border-radius: 8px; font-weight: bold; font-size: 16px; margin-top: 10px;}
        #invite-code-container { display: none; }

        /* --- 核心优化：底部导航栏增高，防误触 --- */
        .bottom-nav { background: #f7f7f7; display: flex; border-top: 1px solid #ddd; padding-bottom: max(25px, env(safe-area-inset-bottom)); padding-top: 5px;}
        .nav-item { flex: 1; text-align: center; padding: 15px 0; font-size: 15px; color: #111; cursor: pointer; }
        .nav-item.active-nav { color: #07c160; font-weight: bold; }
        
        .list-container { flex: 1; overflow-y: auto; background: #fff; }
        .list-item { padding: 18px 15px; border-bottom: 1px solid #eee; display: flex; align-items: center; cursor: pointer; }
        .avatar { width: 45px; height: 45px; background: #07c160; color: white; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: bold; margin-right: 15px; }
        .item-info { flex: 1; font-weight: 500; font-size: 17px; }

        .search-bar { padding: 12px; background: #ededed; display: flex; gap: 8px; }
        .search-bar input { flex: 1; padding: 12px; border: none; border-radius: 6px; font-size: 15px; outline: none; }
        .search-bar button { padding: 0 18px; background: #07c160; color:white; border: none; border-radius: 6px; font-weight: bold; font-size:15px;}
        .request-box { background: #fff; border-bottom: 1px solid #eee; }
        .request-header { background: #f7f7f7; padding: 8px 15px; font-size: 13px; color: #888; }
        
        /* 聊天窗口 */
        #chat-window { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: #ededed; z-index: 999; display: none; flex-direction: column; }
        .back-btn { position: absolute; left: 15px; color: #333; font-size: 16px; cursor: pointer; }
        #msg-box { flex: 1; padding: 15px; overflow-y: auto; display: flex; flex-direction: column; }
        .msg-row { display: flex; margin-bottom: 18px; align-items: flex-start;}
        .msg-row.me { flex-direction: row-reverse; }
        .msg-bubble { max-width: 65%; padding: 14px 18px; border-radius: 10px; font-size: 16px; word-break: break-all; background: #fff; margin: 0 10px; box-shadow: 0 1px 2px rgba(0,0,0,0.1); cursor: pointer;}
        .me .msg-bubble { background: #95ec69; }
        
        /* --- 核心优化：聊天输入框整体增高加宽 --- */
        .chat-input-area { background: #f7f7f7; border-top: 1px solid #ddd; padding: 12px 15px; display: flex; gap: 10px; padding-bottom: max(30px, env(safe-area-inset-bottom)); }
        #chat-input { flex: 1; padding: 14px; border: none; border-radius: 6px; font-size: 16px; outline: none; box-shadow: inset 0 1px 3px rgba(0,0,0,0.05);}
        #send-btn { padding: 10px 22px; background: #07c160; color: white; border: none; border-radius: 6px; font-weight: bold; font-size: 16px;}

        #fav-window { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: #fff; z-index: 1000; display: none; flex-direction: column; }
    </style>
</head>
<body>

    <!-- 登录注册 (含邀请码逻辑) -->
    <div id="auth-page" class="page active">
        <div class="auth-box">
            <h1 style="color:#07c160; font-size: 32px; margin-bottom: 10px;">WeChat 内测版</h1>
            <p style="color:#888; font-size: 14px; margin-bottom: 20px;">全网公开链接 · 仅限邀请注册</p>
            
            <input type="text" id="auth-user" placeholder="输入用户名" autocomplete="off" oninput="checkUser()">
            <input type="password" id="auth-pwd" placeholder="输入密码">
            
            <div id="invite-code-container">
                <input type="text" id="auth-invite" placeholder="输入邀请码 (新用户必填)" style="border: 2px solid #07c160;">
            </div>

            <button onclick="submitAuth()" id="auth-btn">登 录</button>
            <div id="auth-error" style="color:#fa5151; margin-top:10px; font-size:14px;"></div>
        </div>
    </div>

    <!-- 主界面 -->
    <div id="main-app" class="page">
        <div id="tab-friends" class="list-container" style="display:block;">
            <div class="header">通讯录</div>
            <div class="search-bar">
                <input type="text" id="search-name" placeholder="搜全网用户名...">
                <button onclick="sendFriendRequest()">添加</button>
            </div>
            <div id="new-friends-area" class="request-box" style="display:none;">
                <div class="request-header">好友申请</div>
                <div id="request-list"></div>
            </div>
            <!-- 这里就是通讯录，点击直接进入聊天 -->
            <div id="friend-list"></div>
        </div>

        <div id="tab-me" class="list-container" style="display:none; background: #ededed;">
            <div class="header">我</div>
            <div style="background: #fff; padding: 30px 20px; display: flex; align-items: center; margin-top: 10px;">
                <div class="avatar" id="my-avatar">我</div>
                <div class="item-info">
                    <div style="font-size: 22px; font-weight: bold;" id="my-name">用户名</div>
                    <div style="color: #888; margin-top: 5px; font-size: 14px;">内测专属账号</div>
                </div>
            </div>
            <div style="background:#fff; padding:20px; margin-top:10px; display:flex; justify-content:space-between; cursor:pointer;" onclick="openFavorites()">
                <span style="font-size:17px;">⭐ 我的收藏夹</span>
                <span style="color:#888;">〉</span>
            </div>
            <div style="background:#fff; text-align:center; padding:18px; margin-top:20px; color:#fa5151; font-weight:bold; cursor:pointer;" onclick="logout()">退出登录</div>
        </div>

        <div class="bottom-nav">
            <div class="nav-item active-nav" id="nav-friends" onclick="switchTab('friends')">通讯录</div>
            <div class="nav-item" id="nav-me" onclick="switchTab('me')">我</div>
        </div>
    </div>

    <!-- 聊天窗口 -->
    <div id="chat-window">
        <div class="header">
            <span class="back-btn" onclick="closeChat()">〈 返回</span>
            <div id="chat-title">聊天</div>
        </div>
        <div id="msg-box"></div>
        <div class="chat-input-area">
            <input type="text" id="chat-input" placeholder="发消息..." autocomplete="off">
            <button id="send-btn" onclick="sendMsg()">发送</button>
        </div>
    </div>

    <!-- 收藏夹 -->
    <div id="fav-window">
        <div class="header">
            <span class="back-btn" onclick="closeFavorites()">〈 返回</span>
            <div>我的收藏</div>
        </div>
        <div id="fav-list" style="flex:1; overflow-y:auto; background:#ededed;"></div>
    </div>

    <script>
        let currentUser = "";
        let currentTarget = "";
        let pollTimer = null;
        let isNewUser = false;

        // 检测老用户/新用户
        function checkUser() {
            const user = document.getElementById('auth-user').value.trim();
            if(user.length > 0) {
                fetch(`/api/check_user?username=${user}`).then(res => res.json()).then(data => {
                    const inviteBox = document.getElementById('invite-code-container');
                    const btn = document.getElementById('auth-btn');
                    if(data.exists) {
                        inviteBox.style.display = 'none';
                        btn.innerText = '登 录';
                        isNewUser = false;
                    } else {
                        inviteBox.style.display = 'block';
                        btn.innerText = '验证邀请码并注册';
                        isNewUser = true;
                    }
                });
            } else {
                document.getElementById('invite-code-container').style.display = 'none';
                document.getElementById('auth-btn').innerText = '登 录';
            }
        }

        function submitAuth() {
            const user = document.getElementById('auth-user').value.trim();
            const pwd = document.getElementById('auth-pwd').value.trim();
            const invite = document.getElementById('auth-invite').value.trim();
            if(!user || !pwd) return;

            fetch('/api/auth', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({username: user, password: pwd, invite_code: invite})
            }).then(res => res.json()).then(data => {
                if(data.status === 'success') {
                    currentUser = data.username;
                    document.getElementById('my-name').innerText = currentUser;
                    document.getElementById('my-avatar').innerText = currentUser.charAt(0).toUpperCase();
                    
                    document.getElementById('auth-page').classList.remove('active');
                    document.getElementById('main-app').classList.add('active');
                    loadFriendsAndRequests();
                    startPolling();
                } else {
                    document.getElementById('auth-error').innerText = data.msg;
                }
            });
        }

        function logout() { location.reload(); }

        function switchTab(tab) {
            document.getElementById('tab-friends').style.display = 'none';
            document.getElementById('tab-me').style.display = 'none';
            document.getElementById('nav-friends').classList.remove('active-nav');
            document.getElementById('nav-me').classList.remove('active-nav');
            document.getElementById(`tab-${tab}`).style.display = 'block';
            document.getElementById(`nav-${tab}`).classList.add('active-nav');
            if(tab === 'friends') loadFriendsAndRequests();
        }

        function sendFriendRequest() {
            const name = document.getElementById('search-name').value.trim();
            if(!name) return;
            fetch('/api/add_friend', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({friend: name})
            }).then(res => res.json()).then(data => { alert(data.msg); document.getElementById('search-name').value = ''; });
        }

        function loadFriendsAndRequests() {
            fetch('/api/friends_and_requests').then(res => res.json()).then(data => {
                const reqBox = document.getElementById('new-friends-area');
                const reqList = document.getElementById('request-list');
                reqList.innerHTML = '';
                if(data.requests.length > 0) {
                    reqBox.style.display = 'block';
                    data.requests.forEach(req => {
                        reqList.innerHTML += `<div class="list-item">
                            <div class="avatar" style="background:#fa5151">${req.charAt(0).toUpperCase()}</div>
                            <div class="item-info">${req}</div>
                            <button onclick="handleRequest('${req}', 'accept')" style="background:#07c160; color:#fff; border:none; padding:8px 12px; border-radius:6px; margin-right:5px; font-weight:bold;">同意</button>
                            <button onclick="handleRequest('${req}', 'reject')" style="background:#ddd; border:none; padding:8px 12px; border-radius:6px;">拒绝</button>
                        </div>`;
                    });
                } else { reqBox.style.display = 'none'; }

                const fList = document.getElementById('friend-list');
                fList.innerHTML = '';
                // 确保通讯录点击能直接开聊
                data.friends.forEach(f => {
                    fList.innerHTML += `<div class="list-item" onclick="openChat('${f}')">
                        <div class="avatar">${f.charAt(0).toUpperCase()}</div><div class="item-info">${f}</div>
                    </div>`;
                });
            });
        }

        function handleRequest(user, action) {
            fetch('/api/handle_request', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({requester: user, action: action})
            }).then(res => res.json()).then(data => { alert(data.msg); loadFriendsAndRequests(); });
        }

        function openChat(target) {
            currentTarget = target;
            document.getElementById('chat-title').innerText = target;
            document.getElementById('chat-window').style.display = 'flex';
            fetchMessages();
        }
        function closeChat() { document.getElementById('chat-window').style.display = 'none'; currentTarget = ""; }

        function sendMsg() {
            const input = document.getElementById('chat-input');
            const text = input.value.trim();
            if(!text) return;
            fetch('/api/send', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({to: currentTarget, content: text})
            }).then(() => { input.value = ''; fetchMessages(); });
            
            // 保持焦点，方便连续发送
            input.focus(); 
        }

        function addToFavorites(content) {
            if(confirm("⭐ 要把这条消息加入收藏夹吗？")) {
                fetch('/api/add_favorite', {
                    method: 'POST', headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({content: content})
                }).then(res => res.json()).then(data => { alert("已添加到收藏夹！"); });
            }
        }

        let lastMsgCount = 0;
        function fetchMessages() {
            if(!currentTarget) return;
            fetch(`/api/msgs?target=${currentTarget}`).then(res => res.json()).then(msgs => {
                if(msgs.length !== lastMsgCount) {
                    const box = document.getElementById('msg-box'); box.innerHTML = '';
                    msgs.forEach(m => {
                        const isMe = m.from === currentUser;
                        const rowClass = isMe ? 'me' : 'other';
                        const avatarChar = isMe ? currentUser.charAt(0).toUpperCase() : currentTarget.charAt(0).toUpperCase();
                        box.innerHTML += `<div class="msg-row ${rowClass}">
                            <div class="avatar" style="width:40px; height:40px; font-size:18px; margin:0;">${avatarChar}</div>
                            <div class="msg-bubble" onclick="addToFavorites('${m.content}')">${m.content}</div>
                        </div>`;
                    });
                    box.scrollTop = box.scrollHeight;
                    lastMsgCount = msgs.length;
                }
            });
        }

        function openFavorites() {
            document.getElementById('fav-window').style.display = 'flex';
            fetch('/api/get_favorites').then(res => res.json()).then(favs => {
                const list = document.getElementById('fav-list');
                list.innerHTML = '';
                if(favs.length === 0) list.innerHTML = '<div style="text-align:center; padding:30px; color:#888;">收藏夹空空如也</div>';
                favs.forEach(f => {
                    list.innerHTML += `<div style="background:#fff; padding:15px; margin-bottom:10px;">
                        <div style="font-size: 12px; color: #888; margin-bottom: 5px;">${f.time}</div>
                        <div style="font-size: 16px; color: #333; background: #f7f7f7; padding: 10px; border-radius: 4px;">${f.content}</div>
                    </div>`;
                });
            });
        }
        function closeFavorites() { document.getElementById('fav-window').style.display = 'none'; }

        // 回车发送消息
        document.getElementById('chat-input').addEventListener('keypress', function (e) {
            if (e.key === 'Enter') sendMsg();
        });

        function startPolling() {
            pollTimer = setInterval(() => {
                if(currentTarget) fetchMessages();
                else if(document.getElementById('tab-friends').style.display === 'block') loadFriendsAndRequests();
            }, 1000);
        }
    </script>
</body>
</html>
"""

# ==========================================
# 后端 API 接口 (完美支持云端公开链接部署)
# ==========================================

@app.route('/')
def index():
    return render_template_string(HTML_V8)

@app.route('/api/check_user')
def check_user():
    username = request.args.get('username', '').strip()
    users = get_db(DB_USERS)
    return jsonify({"exists": username in users})

@app.route('/api/auth', methods=['POST'])
def auth():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    invite_code = data.get('invite_code', '').strip()
    if not username or not password: return jsonify({"status": "error", "msg": "信息不完整"})
    
    users = get_db(DB_USERS)
    invites = get_db(DB_INVITES)
    
    if username in users:
        # 老用户直接登录，无需邀请码
        if users[username]['password'] != password: return jsonify({"status": "error", "msg": "密码错误"})
    else:
        # 新用户必须校验邀请码
        if not invite_code: return jsonify({"status": "error", "msg": "新用户注册必须填写邀请码！"})
        if invite_code not in invites: return jsonify({"status": "error", "msg": "邀请码无效或已被使用！"})
        
        # 校验通过，烧毁邀请码
        invites.remove(invite_code)
        save_db(DB_INVITES, invites)
        
        users[username] = {"password": password, "friends": [], "requests": [], "favorites": []}
        save_db(DB_USERS, users)
        
    session['user'] = username
    return jsonify({"status": "success", "username": username})

@app.route('/api/add_friend', methods=['POST'])
def add_friend():
    me = session.get('user')
    target = request.json.get('friend')
    users = get_db(DB_USERS)
    if target not in users: return jsonify({"status": "error", "msg": "全网查无此人"})
    if target == me: return jsonify({"status": "error", "msg": "不能添加自己"})
    if target in users[me].get('friends', []): return jsonify({"status": "error", "msg": "你们已经是好友了"})
    if me in users[target].get('requests', []): return jsonify({"status": "error", "msg": "请求已发送，请耐心等待"})
    
    users[target].setdefault('requests', []).append(me)
    save_db(DB_USERS, users)
    return jsonify({"status": "success", "msg": "好友申请已飞速发送！"})

@app.route('/api/friends_and_requests')
def get_friends_and_requests():
    me = session.get('user')
    users = get_db(DB_USERS)
    my_info = users.get(me, {})
    return jsonify({"friends": my_info.get('friends', []), "requests": my_info.get('requests', [])})

@app.route('/api/handle_request', methods=['POST'])
def handle_request():
    me = session.get('user')
    data = request.json
    requester = data.get('requester')
    action = data.get('action')
    users = get_db(DB_USERS)
    if requester in users[me].get('requests', []):
        users[me]['requests'].remove(requester)
        if action == 'accept':
            users[me].setdefault('friends', []).append(requester)
            users[requester].setdefault('friends', []).append(me)
            msg = "已成功添加好友，快去聊天吧！"
        else: msg = "已拒绝该请求"
        save_db(DB_USERS, users)
        return jsonify({"msg": msg})
    return jsonify({"msg": "请求已过期"})

@app.route('/api/send', methods=['POST'])
def send_msg():
    me = session.get('user')
    data = request.json
    msgs = get_db(DB_MSGS)
    msgs.append({"from": me, "to": data['to'], "content": data['content']})
    save_db(DB_MSGS, msgs)
    return jsonify({"status": "ok"})

@app.route('/api/msgs')
def get_msgs():
    me = session.get('user')
    target = request.args.get('target')
    all_msgs = get_db(DB_MSGS)
    private_msgs = [m for m in all_msgs if (m['from'] == me and m['to'] == target) or (m['from'] == target and m['to'] == me)]
    return jsonify(private_msgs)

@app.route('/api/add_favorite', methods=['POST'])
def add_favorite():
    me = session.get('user')
    content = request.json.get('content')
    users = get_db(DB_USERS)
    current_time = time.strftime("%Y-%m-%d %H:%M", time.localtime())
    users[me].setdefault('favorites', []).append({"time": current_time, "content": content})
    save_db(DB_USERS, users)
    return jsonify({"status": "success"})

@app.route('/api/get_favorites')
def get_favorites():
    me = session.get('user')
    users = get_db(DB_USERS)
    return jsonify(users.get(me, {}).get('favorites', []))

# 这行代码在云端服务器（如PythonAnywhere）会被自动忽略，不影响公开链接运行
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT", 5000)))

