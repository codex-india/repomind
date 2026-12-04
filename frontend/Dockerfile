FROM node:22-alpine AS build
WORKDIR /workspace
COPY package.json ./package.json
COPY shared/components/package.json shared/components/package.json
COPY frontend/package.json frontend/package.json
RUN npm install
COPY shared/components shared/components
COPY frontend frontend
RUN npm run build --workspace @ai-engineering-lab/repomind-web

FROM nginx:1.27-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /workspace/frontend/dist /usr/share/nginx/html
EXPOSE 80
