# Etapa 1: compilar la web con Node
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Vite mete la URL de la API en el código al compilar, por eso va como argumento de build
ARG VITE_API_URL=http://127.0.0.1:8000
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

# Etapa 2: servir solo los archivos compilados con nginx (imagen final pequeña, sin Node)
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80