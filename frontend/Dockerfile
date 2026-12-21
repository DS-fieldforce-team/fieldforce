FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.28-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx-security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY nginx-security-headers-swagger.conf /etc/nginx/snippets/security-headers-swagger.conf
COPY --from=build /app/dist/frontend/browser /usr/share/nginx/html
