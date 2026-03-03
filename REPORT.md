# Отчёт о проделанной работе
## Методы тестирования

Для проверки бесперебойности работы буду поочерёдно отключать один экземпляр api сервиса и две ноды postgresql

## Конфигурация nginx

```Properties
events {
    worker_connections 1024;
}

http {
    # Определяем группу серверов (наш бэкенд)
    upstream backend_cluster {
        # Docker Compose resolve имена сервисов. 
        # Мы создадим сервисы api1 и api2
        server api1:8000;
        server api2:8000;
    }

    server {
        listen 80;

        location / {
            proxy_pass http://backend_cluster;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
}
```
## Конфигурация haproxy

Генерируется автоматически, т.к. используется кластерное решение PostgreSQL настроенное с помощью Patroni

```yaml
  haproxy-postgres:
    image: ${PATRONI_TEST_IMAGE:-webadm/patroni:v4.1.0}
    container_name: haproxy-postgres
    hostname: haproxy-postgres
    networks:
      - network-db-postgres
      - network-application
    ports:
      - "5000:5000"
      - "5001:5001"
    command: haproxy
    environment: &node_env
      ETCDCTL_ENDPOINTS: http://etcd1:2379,http://etcd2:2379,http://etcd3:2379
      PATRONI_ETCD3_HOSTS: "'etcd1:2379','etcd2:2379','etcd3:2379'"
      PATRONI_SCOPE: demo
      PATRONI_RESTAPI_USERNAME: "admin"
      PATRONI_RESTAPI_PASSWORD: "admin"
      PATRONI_SUPERUSER_USERNAME: "${POSTGRES_USER:-root}"
      PATRONI_SUPERUSER_PASSWORD: "${POSTGRES_PASSWORD:-password}"
      PATRONI_REPLICATION_USERNAME: "replicator"
      PATRONI_REPLICATION_PASSWORD: "replicate"
      PATRONI_admin_PASSWORD: "admin"
      PATRONI_admin_OPTIONS: "createdb,createrole"
```

Для примера приведена конфигурация haproxy для настройки доступа к кластеру rabbitmq, которая использовалась в дипломной работе

```
global
    log stdout format raw local0

defaults
    log     global
    mode    tcp
    option  tcplog
    option  dontlognull
    timeout connect 5000
    timeout client  50000
    timeout server  50000
    retries 3

# Панель статистики HAProxy (доступна на порту 8404)
frontend stats
    bind *:8404
    mode http
    stats enable
    stats uri /
    stats refresh 10s

# Балансировка AMQP трафика (Порт 5672)
frontend amqp_front
    bind *:5672
    mode tcp
    # Используем roundrobin для распределения соединений
    default_backend amqp_back

backend amqp_back
    balance roundrobin
    # Проверка здоровья: отправляем TCP пакет, ждем ответ.
    # Если нода упала, HAProxy перестает слать туда трафик.
    option tcp-check
    tcp-check connect port 5672
    server db-rabbitmq-node-01 db-rabbitmq-node-01:5672 check inter 5s rise 2 fall 3
    server db-rabbitmq-node-02 db-rabbitmq-node-02:5672 check inter 5s rise 2 fall 3
    server db-rabbitmq-node-03 db-rabbitmq-node-03:5672 check inter 5s rise 2 fall 3

# Балансировка UI Управления (Порт 15672)
frontend mgmt_front
    bind *:15672
    mode tcp
    default_backend mgmt_back

backend mgmt_back
    balance roundrobin
    option tcp-check
    tcp-check connect port 15672
    server db-rabbitmq-node-01_mgmt db-rabbitmq-node-01:15672 check inter 5s rise 2 fall 3
    server db-rabbitmq-node-02_mgmt db-rabbitmq-node-02:15672 check inter 5s rise 2 fall 3
    server db-rabbitmq-node-03_mgmt db-rabbitmq-node-03:15672 check inter 5s rise 2 fall 3
```

## Проведение тестирования

### Расположение окон с логами данных
![Логи](.images/img_logs.jpg)
### Поднять кластерное решение PostgreSQL.
![Кластер PostgreSQL](.images/img001.jpg)
### Реализовать соединение со слейвами PostgreSQL через haproxy.
![Подключение к PostgreSQL](.images/img002.jpg)
### Поднять несколько приложений и обеспечить их балансировку через nginx.
![Несколько экземпляров сервиса](.images/img003.jpg)
Конфигурация Nginx представлена выше
### Воспроизвести нагрузку.
Запускаем скрипт? который генерирует задачи
```bash
python client_script.py --limit 1000
```
![Постановка задач](.images/img004.jpg)
### Под нагрузкой отключаем два из трёх контейнеров PostgreSQL. Убедится, что система осталась работоспособной.
![Отключены две ноды PostgreSQL](.images/img005.jpg)
Видим, что отключены две ноды, но ошибок нет и сервисы продолжают функционировать

### Под нагрузкой отключаем один из двух контейнеров бэкенда. Убедится, что система осталась работоспособной.
![Отключены один контейнер сервиса](.images/img006.jpg)
Видим, что один из сервисов упал, но сама система продолжает работу и ошибок обработок данных нет
