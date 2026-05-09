#!/bin/bash
# aliyun-deploy.sh - 阿里云ECS部署脚本

# ===========================================
# 使用方法：
# 1. 在阿里云创建ECS实例（Ubuntu 20.04）
# 2. 在本地运行: ./aliyun-deploy.sh
# 3. 输入您的ECS公网IP和SSH密码
# ===========================================

echo "🚀 阿里云ECS部署脚本"
echo "=========================================="

# 读取配置
read -p "请输入阿里云ECS公网IP地址: " SERVER_IP
read -p "请输入SSH用户名 (默认ubuntu): " SSH_USER
SSH_USER=${SSH_USER:-ubuntu}
read -p "请输入SSH密码: " -s SSH_PASS
echo ""

# 测试连接
echo "🔗 测试服务器连接..."
ping -c 1 $SERVER_IP > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "❌ 无法连接到服务器 $SERVER_IP，请检查IP是否正确"
    exit 1
fi
echo "✅ 服务器连接正常"

# 安装依赖
echo "📦 在服务器上安装依赖..."
sshpass -p "$SSH_PASS" ssh -o StrictHostKeyChecking=no $SSH_USER@$SERVER_IP << 'ENDSSH'
    echo "🔄 更新系统..."
    sudo apt update && sudo apt upgrade -y
    
    echo "🐍 安装Python环境..."
    sudo apt install -y python3 python3-pip python3-venv nginx
    
    echo "📁 创建应用目录..."
    sudo mkdir -p /var/www/tuoding-tool
    sudo chown -R $USER:$USER /var/www/tuoding-tool
    
    echo "🔧 配置防火墙..."
    sudo ufw allow 22/tcp
    sudo ufw allow 80/tcp
    sudo ufw allow 443/tcp
    sudo ufw --force enable
    
    echo "✅ 服务器环境配置完成"
ENDSSH

if [ $? -eq 0 ]; then
    echo "✅ 服务器依赖安装成功"
else
    echo "❌ 服务器依赖安装失败"
    exit 1
fi

# 部署应用
echo "📤 部署应用代码..."
sshpass -p "$SSH_PASS" ssh -o StrictHostKeyChecking=no $SSH_USER@$SERVER_IP << 'ENDSSH'
    cd /var/www/tuoding-tool
    
    echo "📥 克隆代码仓库..."
    git clone https://github.com/libaitong168/tuoding-tool.git .
    
    echo "🐍 创建虚拟环境..."
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    pip install gunicorn
    
    echo "⚙️ 配置Gunicorn systemd服务..."
    sudo tee /etc/systemd/system/tuoding-tool.service > /dev/null << 'EOF'
[Unit]
Description=Gunicorn instance for tuoding-tool
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/var/www/tuoding-tool
Environment="PATH=/var/www/tuoding-tool/venv/bin"
ExecStart=/var/www/tuoding-tool/venv/bin/gunicorn --workers 3 --bind unix:tuoding.sock app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

    echo "🔄 启动Gunicorn服务..."
    sudo systemctl daemon-reload
    sudo systemctl enable tuoding-tool
    sudo systemctl start tuoding-tool
    
    echo "⚙️ 配置Nginx反向代理..."
    sudo tee /etc/nginx/sites-available/tuoding-tool > /dev/null << 'EOF'
server {
    listen 80;
    server_name _;
    
    location / {
        include proxy_params;
        proxy_pass http://unix:/var/www/tuoding-tool/tuoding.sock;
    }
}
EOF

    sudo ln -sf /etc/nginx/sites-available/tuoding-tool /etc/nginx/sites-enabled/
    sudo rm -f /etc/nginx/sites-enabled/default
    sudo nginx -t && sudo systemctl reload nginx
    
    echo "🔧 开放80端口..."
    sudo ufw allow 80/tcp
    
    echo "✅ 部署完成！"
ENDSSH

echo "🎉 部署完成！"
echo "请访问: http://$SERVER_IP"
echo ""
echo "管理命令:"
echo "  查看状态: sudo systemctl status tuoding-tool"
echo "  重启服务: sudo systemctl restart tuoding-tool"
echo "  查看日志: sudo journalctl -u tuoding-tool -f"
