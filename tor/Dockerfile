FROM alpine:3.19

# su-exec: lightweight privilege-drop tool (like gosu)
RUN apk add --no-cache tor su-exec

COPY torrc /etc/tor/torrc
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

VOLUME ["/var/lib/tor"]

ENTRYPOINT ["/entrypoint.sh"]
