# ---- 阶段 1：构建前端 ----
FROM node:22-alpine AS builder

WORKDIR /app

# 先只拷 package 文件，利用缓存
COPY package.json package-lock.json* ./
RUN npm ci

# 构建参数：API 基础路径（默认 /api/v1，与 nginx 反向代理一致）
ARG VITE_API_BASE=/api/v1
ENV VITE_API_BASE=$VITE_API_BASE

# 构建参数：数据源（api = 打后端，mock = 用前端假数据）
ARG VITE_DATA_SOURCE=api
ENV VITE_DATA_SOURCE=$VITE_DATA_SOURCE

# 拷贝源码并构建（跳过 typecheck 加速 CI/CD）
COPY . .
RUN npx vite build

# ---- 阶段 2：Nginx 服务 ----
FROM nginx:alpine

# 删掉默认配置
RUN rm /etc/nginx/conf.d/default.conf

# 拷贝自定义 nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 拷贝构建产物
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
