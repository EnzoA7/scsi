FROM rabbitmq:4.1-management

COPY docker/entrypoint.rabbitmq.sh /usr/local/bin/entrypoint-scsi.sh
RUN chmod +x /usr/local/bin/entrypoint-scsi.sh

ENTRYPOINT ["entrypoint-scsi.sh"]
CMD ["rabbitmq-server"]
