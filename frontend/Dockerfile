FROM node:22-alpine AS build
WORKDIR /srv
COPY package*.json ./
RUN npm ci
COPY src src
COPY public public
COPY index.html vite.config.js ./
RUN npm run build
FROM nginx:alpine
COPY --from=build /srv/dist /usr/share/nginx/html
