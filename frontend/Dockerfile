# Build stage
# Cambiamos a la imagen completa de Node 20 por ser más estable con módulos nativos (esbuild, rollup)
FROM node:20 as build-stage

WORKDIR /app

# Instalar dependencias
COPY package*.json ./
RUN npm install

# Copiar código y build
COPY . .
# Argumentos de construcción para inyectar variables de entorno en Vite
ARG VITE_API_BASE_URL
ARG VITE_WS_URL
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_WS_URL=$VITE_WS_URL

# Aumentamos más el límite de memoria (4GB) para manejar Plotly.js y Vite 7 durante el build
ENV NODE_OPTIONS="--max-old-space-size=4096"

# Ejecutamos vite build directamente saltándonos tsc (Type Check) para ahorrar memoria y tiempo
RUN npx vite build

# Production stage
FROM nginx:stable-alpine as production-stage

# Copiar archivos generados
COPY --from=build-stage /app/dist /usr/share/nginx/html

# Copiar configuración de Nginx
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
