FROM node:22-alpine AS build
WORKDIR /app
COPY package.json .
RUN --mount=type=cache,target=/root/.npm npm install --no-audit --no-fund
COPY angular.json tsconfig*.json ./
COPY src src
RUN npm run build -- --configuration production

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/food-ui/browser/ /usr/share/nginx/html/
EXPOSE 8080
