#!/bin/bash

# Exit on error
set -e

echo "🔧 Setting up development environment..."

# Update package lists
sudo apt-get update

# Install system dependencies
echo "📦 Installing system dependencies..."
sudo apt-get install -y --no-install-recommends \
  build-essential \
  libpq-dev \
  postgresql-client \
  git \
  curl \
  wget \
  vim \
  nano \
  bubblewrap \
  socat

# Upgrade pip, setuptools, and wheel
echo "⬆️  Upgrading pip and build tools..."
pip install --upgrade pip setuptools wheel

# Install Python dependencies
echo "📚 Installing Python dependencies..."
if [ -f "requirements.txt" ]; then
  pip install -r requirements.txt
fi
if [ -f "requirements-dev.txt" ]; then
  pip install -r requirements-dev.txt
fi

# Install development dependencies (pytest, black, etc.)
echo "🧪 Installing development dependencies..."
pip install \
  "pytest>=7.0.0" \
  "pytest-django>=4.5.0" \
  "pytest-cov>=4.0.0" \
  "black>=23.0.0" \
  "ruff>=0.1.0" \
  "ipython>=8.0.0" \
  "django-extensions>=3.2.0"

# Cria um .env de desenvolvimento (SQLite, DEBUG) se ainda não existir
if [ ! -f ".env" ]; then
  echo "🗝️  Criando .env de desenvolvimento..."
  cat > .env <<ENV
SECRET_KEY=dev-$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost,.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}
CSRF_TRUSTED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000${CODESPACE_NAME:+,https://${CODESPACE_NAME}-8000.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}}
SECURE_SSL_REDIRECT=False
ORGAO_NOME_COMPLETO=Conselho Regional de Corretores de Imóveis de Santa Catarina - 11ª Região (CRECI-SC)
ENV
fi

# Prepara o banco de desenvolvimento e um superusuário (somente se ainda não houver usuários)
echo "🗄️  Aplicando migrações..."
python manage.py migrate --noinput
python manage.py shell -c "
from django.contrib.auth import get_user_model
U = get_user_model()
if not U.objects.exists():
    U.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print('Superusuário de desenvolvimento criado: admin / admin123')
"

# Create Django superuser prompt
echo ""
echo "✨ Development environment setup complete!"
echo ""
echo "📝 Quick start:"
echo "  - Run migrations: python manage.py migrate"
echo "  - Create superuser: python manage.py createsuperuser"
echo "  - Start dev server: python manage.py runserver"
echo "  - Run tests: pytest"
echo ""
