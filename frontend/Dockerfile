# Frontend image. Two targets:
#   dev  = Vite dev server with hot reload (source mounted from your computer)
#   prod = the React app built to static files, served by Nginx, which also forwards
#          /api and the admin panel to Django (Gunicorn).
FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# ---------- Development ----------
FROM deps AS dev
EXPOSE 5173
CMD ["npm", "run", "dev"]

# ---------- Production build ----------
FROM deps AS build
COPY . .
RUN npm run build

# ---------- Production server ----------
FROM nginx:stable-alpine AS prod
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
