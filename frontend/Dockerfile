FROM node:20-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

EXPOSE 5178

CMD ["sh", "-c", "npm run dev -- --host 0.0.0.0 --port ${VITE_PORT:-5178}"]
