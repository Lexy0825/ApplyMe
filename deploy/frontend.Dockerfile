# Frontend Vite/React compilato e servito da nginx, che fa anche da proxy
# same-origin verso il backend (così la CSP può restare connect-src 'self').
FROM node:22-alpine AS build

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
# Valori pubblici, incorporati nel bundle al build (la anon key è pubblica per
# progetto: la sicurezza sta nelle policy RLS, non nel segreto).
ARG VITE_API_BASE_URL=""
ARG VITE_SUPABASE_URL=""
ARG VITE_SUPABASE_ANON_KEY=""
ARG VITE_BUSINESS_PORTAL_URL=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_SUPABASE_URL=$VITE_SUPABASE_URL \
    VITE_SUPABASE_ANON_KEY=$VITE_SUPABASE_ANON_KEY \
    VITE_BUSINESS_PORTAL_URL=$VITE_BUSINESS_PORTAL_URL
RUN npm run build

FROM nginx:1.27-alpine

COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
