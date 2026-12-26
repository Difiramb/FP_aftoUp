# Используем официальный образ Python (на нём основан Bothost)
FROM python:3.11-slim

# Устанавливаем Chrome и Chromedriver, а также зависимости для их работы
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    unzip \
    && wget -q -O - https://dl-ssl.google.com/linux/linux_signing_key.pub | apt-key add - \
    && sh -c 'echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google-chrome.list' \
    && apt-get update && apt-get install -y google-chrome-stable \
    && wget -O /tmp/chromedriver.zip https://storage.googleapis.com/chrome-for-testing-public/`curl -s https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json | grep -o '"url": "[^"]*linux64[^"]*"' | head -1 | cut -d'"' -f4` \
    && unzip /tmp/chromedriver.zip chromedriver -d /usr/local/bin/ \
    && chmod +x /usr/local/bin/chromedriver \
    && rm /tmp/chromedriver.zip \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Создаём рабочую папку
WORKDIR /app

# Копируем файлы проекта
COPY . .

# Скачиваем готовый бинарник (сборка под Linux)
# Если бинарник не скачивается, его нужно собрать вручную (см. ниже)
RUN wget -O /app/funpayupdater https://github.com/dismoralzor/funpayUpdate/releases/latest/download/funpayupdater-linux-amd64 \
    && chmod +x /app/funpayupdater

# Запускаем бота
CMD ["/app/funpayupdater"]