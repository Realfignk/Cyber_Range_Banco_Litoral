FROM banco-litoral/utilidades-nginx-base:1 AS base
COPY nginx.conf /etc/nginx/nginx.conf
USER 101:101
ENTRYPOINT ["nginx"]
CMD ["-g", "daemon off;"]

FROM base AS transferencia
COPY transferencia.conf /etc/nginx/servicio.conf
COPY archivos/ /srv/archivos/

FROM base AS portal
COPY portal.conf /etc/nginx/servicio.conf
COPY portal/ /srv/portal/

FROM base AS pasarela
COPY pasarela.conf /etc/nginx/servicio.conf
