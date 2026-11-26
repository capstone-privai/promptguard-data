# infra-config-v1 part 1 coverage

104 sections, 751 items, 3755 examples (every item exactly 5). Per item: coverage.csv. No values here.

| # | group | section | items | examples | gold | not gold | label kinds |
|---|---|---|---|---|---|---|---|
| 1 | 컨테이너 / 오케스트레이션 | `.env` / `.env.production` / `.env.local` | 6 | 30 | 25 | 20 | gold:PASSWORD 7, gold:PRIVATE_KEY 5, gold:SECRET 8, gold:TOKEN 5, setting 20 |
| 2 | 컨테이너 / 오케스트레이션 | `docker-compose.yml` | 10 | 50 | 20 | 50 | gold:PASSWORD 10, gold:SECRET 5, gold:TOKEN 5, reference 45, setting 5 |
| 3 | 컨테이너 / 오케스트레이션 | `Dockerfile` | 6 | 30 | 15 | 35 | gold:PASSWORD 7, gold:SECRET 7, gold:TOKEN 1, reference 30, setting 5 |
| 4 | 컨테이너 / 오케스트레이션 | `~/.docker/config.json` | 9 | 45 | 30 | 20 | gold:PASSWORD 10, gold:TOKEN 20, identifier 5, setting 15 |
| 5 | 컨테이너 / 오케스트레이션 | Kubernetes Secret 매니페스트 | 12 | 60 | 60 | 35 | gold:PASSWORD 14, gold:PRIVATE_KEY 10, gold:SECRET 25, gold:TOKEN 11, identifier 10, public_key 10, setting 15 |
| 6 | 컨테이너 / 오케스트레이션 | Kubernetes ConfigMap | 2 | 10 | 5 | 15 | gold:PASSWORD 1, gold:SECRET 4, public_key 5, setting 10 |
| 7 | 컨테이너 / 오케스트레이션 | `~/.kube/config` | 15 | 75 | 45 | 55 | gold:PASSWORD 10, gold:PRIVATE_KEY 5, gold:SECRET 8, gold:TOKEN 22, identifier 20, public_key 5, reference 15, setting 15 |
| 8 | 컨테이너 / 오케스트레이션 | Helm `values.yaml` | 9 | 45 | 35 | 30 | gold:PASSWORD 30, gold:SECRET 5, identifier 5, reference 20, setting 5 |
| 9 | 컨테이너 / 오케스트레이션 | `kustomization.yaml` | 7 | 35 | 15 | 50 | gold:PASSWORD 10, gold:SECRET 5, reference 25, setting 25 |
| 10 | IaC | `*.tf` | 16 | 80 | 67 | 13 | gold:ACCESS_KEY 5, gold:PASSWORD 17, gold:PRIVATE_KEY 7, gold:SECRET 13, gold:TOKEN 25, reference 3, setting 10 |
| 11 | IaC | `terraform.tfvars`, `*.auto.tfvars` | 1 | 5 | 10 | 0 | gold:PASSWORD 5, gold:SECRET 5 |
| 12 | IaC | `terraform.tfstate` | 6 | 30 | 20 | 15 | gold:ACCESS_KEY 5, gold:PASSWORD 10, gold:SECRET 5, reference 5, setting 10 |
| 13 | IaC | `credentials.tfrc.json`, `.terraformrc` | 3 | 15 | 10 | 10 | gold:TOKEN 10, setting 10 |
| 14 | IaC | `Pulumi.<stack>.yaml` | 5 | 25 | 5 | 20 | encrypted 15, gold:SECRET 2, gold:TOKEN 3, setting 5 |
| 15 | IaC | CloudFormation 템플릿 | 4 | 20 | 10 | 10 | gold:PASSWORD 10, reference 5, setting 5 |
| 16 | IaC | Ansible inventory/hosts, `group_vars/`, `host_vars/` | 4 | 20 | 10 | 10 | encrypted 5, gold:PASSWORD 10, reference 5 |
| 17 | IaC | `*.pkr.hcl` (Packer) | 6 | 30 | 35 | 15 | gold:ACCESS_KEY 5, gold:PASSWORD 20, gold:SECRET 5, gold:TOKEN 5, non_credential 5, reference 10 |
| 18 | IaC | `Vagrantfile` | 4 | 20 | 25 | 10 | gold:ACCESS_KEY 5, gold:PASSWORD 10, gold:SECRET 5, gold:TOKEN 5, reference 10 |
| 19 | IaC | `knife.rb` (Chef, config.rb와 동일 설정) | 6 | 30 | 30 | 30 | gold:ACCESS_KEY 5, gold:PASSWORD 10, gold:SECRET 10, gold:TOKEN 5, reference 25, setting 5 |
| 20 | IaC | Puppet Hiera yaml | 6 | 30 | 5 | 40 | encrypted 5, gold:PASSWORD 5, reference 25, setting 10 |
| 21 | CI/CD | `.github/workflows/*.yml` | 8 | 40 | 27 | 33 | gold:PASSWORD 18, gold:SECRET 4, gold:TOKEN 5, identifier 10, reference 8, setting 15 |
| 22 | CI/CD | `.gitlab-ci.yml` | 10 | 50 | 20 | 40 | gold:PASSWORD 10, gold:SECRET 5, gold:TOKEN 5, identifier 5, reference 25, setting 10 |
| 23 | CI/CD | `Jenkinsfile` | 4 | 20 | 10 | 30 | gold:PASSWORD 5, gold:SECRET 5, reference 30 |
| 24 | CI/CD | Jenkins `credentials.xml` | 7 | 35 | 16 | 79 | encrypted 29, gold:PASSWORD 8, gold:PRIVATE_KEY 4, gold:TOKEN 4, identifier 10, reference 35, setting 5 |
| 25 | CI/CD | `.circleci/config.yml` | 6 | 30 | 29 | 26 | gold:ACCESS_KEY 5, gold:PASSWORD 12, gold:SECRET 10, gold:TOKEN 2, identifier 25, reference 1 |
| 26 | CI/CD | `.travis.yml` | 7 | 35 | 38 | 10 | encrypted 5, gold:ACCESS_KEY 5, gold:PASSWORD 7, gold:SECRET 13, gold:TOKEN 13, identifier 5 |
| 27 | CI/CD | `bitbucket-pipelines.yml` | 6 | 30 | 22 | 26 | gold:ACCESS_KEY 6, gold:PASSWORD 8, gold:SECRET 8, identifier 10, reference 6, setting 10 |
| 28 | CI/CD | `azure-pipelines.yml` | 6 | 30 | 27 | 18 | gold:PASSWORD 20, gold:SECRET 6, gold:TOKEN 1, reference 13, setting 5 |
| 29 | CI/CD | `buildspec.yml` | 4 | 20 | 5 | 15 | gold:SECRET 5, reference 10, setting 5 |
| 30 | CI/CD | `cloudbuild.yaml` | 6 | 30 | 15 | 30 | encrypted 10, gold:PASSWORD 5, gold:SECRET 5, gold:TOKEN 5, reference 20 |
| 31 | CI/CD | `.drone.yml` | 6 | 30 | 10 | 40 | encrypted 5, gold:PASSWORD 8, gold:TOKEN 2, reference 35 |
| 32 | 클라우드 CLI 자격증명 | `~/.aws/credentials` | 4 | 20 | 60 | 0 | gold:ACCESS_KEY 25, gold:SECRET 25, gold:TOKEN 10 |
| 33 | 클라우드 CLI 자격증명 | `~/.aws/config` | 5 | 25 | 17 | 63 | code 3, gold:ACCESS_KEY 5, gold:SECRET 7, gold:TOKEN 5, identifier 20, reference 5, setting 35 |
| 34 | 클라우드 CLI 자격증명 | GCP 서비스 계정 키 JSON | 8 | 40 | 40 | 155 | gold:PRIVATE_KEY 40, identifier 90, setting 65 |
| 35 | 클라우드 CLI 자격증명 | `application_default_credentials.json` | 16 | 80 | 115 | 170 | code 5, gold:PRIVATE_KEY 10, gold:SECRET 45, gold:TOKEN 60, identifier 50, reference 15, setting 100 |
| 36 | 클라우드 CLI 자격증명 | `~/.azure/` | 6 | 30 | 24 | 55 | gold:SECRET 7, gold:TOKEN 17, identifier 42, reference 3, setting 10 |
| 37 | 클라우드 CLI 자격증명 | `~/.oci/config` | 7 | 35 | 5 | 180 | gold:PASSWORD 5, identifier 105, reference 40, setting 35 |
| 38 | 클라우드 CLI 자격증명 | `~/.s3cfg` | 5 | 25 | 40 | 10 | gold:ACCESS_KEY 15, gold:PASSWORD 5, gold:SECRET 15, gold:TOKEN 5, reference 10 |
| 39 | 클라우드 CLI 자격증명 | `~/.boto` | 11 | 55 | 75 | 25 | gold:ACCESS_KEY 25, gold:PASSWORD 10, gold:SECRET 30, gold:TOKEN 10, identifier 10, reference 15 |
| 40 | 클라우드 CLI 자격증명 | `rclone.conf` | 5 | 25 | 47 | 9 | code 1, gold:ACCESS_KEY 3, gold:PASSWORD 12, gold:PRIVATE_KEY 4, gold:SECRET 9, gold:TOKEN 19, hash 2, identifier 2, reference 4 |
| 41 | 클라우드 CLI 자격증명 | `~/.netrc` | 5 | 25 | 30 | 15 | gold:PASSWORD 27, gold:TOKEN 3, identifier 5, setting 10 |
| 42 | 클라우드 CLI 자격증명 | `~/.git-credentials` | 3 | 15 | 20 | 5 | gold:PASSWORD 5, gold:TOKEN 15, identifier 5 |
| 43 | 클라우드 CLI 자격증명 | `~/.vault-token` | 4 | 20 | 20 | 0 | gold:TOKEN 20 |
| 44 | 패키지 레지스트리 / 모니터링 | `~/.npmrc` | 7 | 35 | 15 | 25 | gold:PASSWORD 5, gold:TOKEN 10, identifier 10, reference 15 |
| 45 | 패키지 레지스트리 / 모니터링 | `.yarnrc.yml` | 8 | 40 | 35 | 10 | gold:PASSWORD 20, gold:TOKEN 15, reference 5, setting 5 |
| 46 | 패키지 레지스트리 / 모니터링 | `~/.pypirc` | 3 | 15 | 5 | 10 | gold:PASSWORD 2, gold:TOKEN 3, identifier 5, setting 5 |
| 47 | 패키지 레지스트리 / 모니터링 | `pip.conf` | 5 | 25 | 15 | 10 | gold:PASSWORD 11, gold:TOKEN 4, reference 10 |
| 48 | 패키지 레지스트리 / 모니터링 | `~/.m2/settings.xml` | 6 | 30 | 13 | 17 | encrypted 2, gold:PASSWORD 12, gold:TOKEN 1, identifier 10, reference 5 |
| 49 | 패키지 레지스트리 / 모니터링 | `gradle.properties` | 12 | 60 | 45 | 30 | gold:PASSWORD 35, gold:PRIVATE_KEY 5, gold:TOKEN 5, identifier 25, reference 5 |
| 50 | 패키지 레지스트리 / 모니터링 | `NuGet.config` | 8 | 40 | 15 | 30 | encrypted 20, gold:PASSWORD 13, gold:TOKEN 2, identifier 5, setting 5 |
| 51 | 패키지 레지스트리 / 모니터링 | Composer `auth.json` | 8 | 40 | 45 | 5 | gold:ACCESS_KEY 5, gold:PASSWORD 3, gold:SECRET 5, gold:TOKEN 32, identifier 5 |
| 52 | 패키지 레지스트리 / 모니터링 | `~/.gem/credentials` | 3 | 15 | 25 | 0 | gold:SECRET 25 |
| 53 | 패키지 레지스트리 / 모니터링 | `prometheus.yml` | 20 | 100 | 98 | 55 | gold:ACCESS_KEY 15, gold:PASSWORD 20, gold:PRIVATE_KEY 10, gold:SECRET 35, gold:TOKEN 18, identifier 23, public_key 5, reference 27 |
| 54 | 패키지 레지스트리 / 모니터링 | `alertmanager.yml` | 25 | 125 | 88 | 55 | gold:ACCESS_KEY 5, gold:PASSWORD 6, gold:SECRET 53, gold:TOKEN 24, identifier 6, reference 47, setting 2 |
| 55 | 패키지 레지스트리 / 모니터링 | `grafana.ini` | 19 | 95 | 82 | 33 | gold:PASSWORD 50, gold:SECRET 27, gold:TOKEN 5, identifier 10, reference 23 |
| 56 | 패키지 레지스트리 / 모니터링 | `datadog.yaml` | 6 | 30 | 35 | 15 | code 5, gold:PASSWORD 5, gold:SECRET 30, reference 5, setting 5 |
| 57 | 패키지 레지스트리 / 모니터링 | `newrelic.yml` | 2 | 10 | 10 | 5 | gold:PASSWORD 5, gold:SECRET 5, identifier 5 |
| 58 | 패키지 레지스트리 / 모니터링 | `filebeat.yml` | 10 | 50 | 45 | 35 | gold:PASSWORD 35, gold:SECRET 5, gold:TOKEN 5, identifier 25, reference 10 |
| 59 | 패키지 레지스트리 / 모니터링 | `logstash.conf` (플러그인 옵션) | 16 | 80 | 120 | 15 | gold:ACCESS_KEY 5, gold:PASSWORD 83, gold:SECRET 27, gold:TOKEN 5, identifier 11, reference 2, setting 2 |
| 60 | 패키지 레지스트리 / 모니터링 | `logstash.yml` / keystore (짧게) | 5 | 25 | 20 | 14 | gold:PASSWORD 16, gold:SECRET 4, identifier 4, reference 10 |
| 61 | 앱 프레임워크 | `application.yml` / `application.properties` (Spring Boot) | 44 | 220 | 301 | 9 | gold:PASSWORD 223, gold:PRIVATE_KEY 11, gold:SECRET 47, gold:TOKEN 20, hash 5, reference 4 |
| 62 | 앱 프레임워크 | `config/database.yml` (Rails) | 3 | 15 | 8 | 7 | gold:PASSWORD 8, reference 7 |
| 63 | 앱 프레임워크 | `config/master.key` (Rails) | 1 | 5 | 6 | 0 | gold:SECRET 6 |
| 64 | 앱 프레임워크 | `config/credentials.yml.enc` (Rails) | 1 | 5 | 0 | 5 | encrypted 5 |
| 65 | 앱 프레임워크 | `settings.py` (Django) | 9 | 45 | 43 | 15 | gold:PASSWORD 26, gold:SECRET 17, identifier 10, reference 5 |
| 66 | 앱 프레임워크 | `wp-config.php` | 7 | 35 | 50 | 25 | gold:PASSWORD 10, gold:SECRET 40, identifier 10, reference 10, setting 5 |
| 67 | 앱 프레임워크 | `appsettings.json` (.NET) | 9 | 45 | 50 | 45 | gold:PASSWORD 15, gold:SECRET 35, identifier 20, reference 10, setting 15 |
| 68 | 앱 프레임워크 | `serverless.yml` (Serverless Framework, AWS) | 11 | 55 | 23 | 32 | gold:PASSWORD 5, gold:SECRET 18, identifier 5, reference 27 |
| 69 | 앱 프레임워크 | `app.yaml` (Google App Engine) | 3 | 15 | 15 | 10 | code 5, gold:PASSWORD 5, gold:SECRET 5, gold:TOKEN 5, setting 5 |
| 70 | 앱 프레임워크 | `netlify.toml` | 7 | 35 | 30 | 15 | descriptor 5, gold:PASSWORD 5, gold:SECRET 20, gold:TOKEN 5, reference 10 |
| 71 | 앱 프레임워크 | `vercel.json` | 3 | 15 | 6 | 14 | gold:SECRET 3, gold:TOKEN 3, reference 4, setting 10 |
| 72 | 앱 프레임워크 | `google-services.json` | 5 | 25 | 25 | 25 | gold:SECRET 25, identifier 25 |
| 73 | 앱 프레임워크 | `firebase.json` | 3 | 15 | 5 | 30 | gold:SECRET 5, identifier 10, reference 15, setting 5 |
| 74 | DB / 메시징 / 웹서버 | `.my.cnf` / `my.cnf` | 3 | 15 | 5 | 10 | gold:PASSWORD 5, reference 5, setting 5 |
| 75 | DB / 메시징 / 웹서버 | `.pgpass` | 1 | 5 | 10 | 0 | gold:PASSWORD 10 |
| 76 | DB / 메시징 / 웹서버 | `redis.conf` | 9 | 45 | 25 | 25 | gold:PASSWORD 25, hash 5, identifier 5, reference 15 |
| 77 | DB / 메시징 / 웹서버 | `mongod.conf` | 9 | 45 | 20 | 25 | gold:PASSWORD 20, identifier 5, reference 20 |
| 78 | DB / 메시징 / 웹서버 | `elasticsearch.yml` | 13 | 65 | 60 | 15 | gold:PASSWORD 60, reference 15 |
| 79 | DB / 메시징 / 웹서버 | `kibana.yml` | 15 | 75 | 55 | 25 | gold:PASSWORD 35, gold:SECRET 15, gold:TOKEN 5, identifier 5, reference 20 |
| 80 | DB / 메시징 / 웹서버 | `rabbitmq.conf` | 8 | 40 | 21 | 29 | encrypted 4, gold:PASSWORD 16, gold:SECRET 5, identifier 10, reference 15 |
| 81 | DB / 메시징 / 웹서버 | Kafka `server.properties` | 10 | 50 | 50 | 10 | gold:PASSWORD 40, gold:PRIVATE_KEY 5, gold:SECRET 5, reference 10 |
| 82 | DB / 메시징 / 웹서버 | JAAS `.conf` | 6 | 30 | 25 | 25 | gold:PASSWORD 25, identifier 5, reference 5, setting 15 |
| 83 | DB / 메시징 / 웹서버 | `nginx.conf` | 7 | 35 | 5 | 30 | gold:TOKEN 5, reference 30 |
| 84 | DB / 메시징 / 웹서버 | `.htpasswd` | 1 | 5 | 0 | 10 | hash 10 |
| 85 | DB / 메시징 / 웹서버 | `haproxy.cfg` | 6 | 30 | 15 | 20 | gold:PASSWORD 10, gold:TOKEN 5, hash 5, reference 10, setting 5 |
| 86 | DB / 메시징 / 웹서버 | `traefik.yml` | 16 | 80 | 28 | 77 | gold:PASSWORD 5, gold:SECRET 7, gold:TOKEN 16, hash 13, identifier 5, reference 24, setting 35 |
| 87 | DB / 메시징 / 웹서버 | `acme.json` | 6 | 30 | 60 | 50 | gold:PRIVATE_KEY 60, identifier 10, public_key 30, setting 10 |
| 88 | DB / 메시징 / 웹서버 | `httpd.conf` | 10 | 50 | 15 | 35 | gold:PASSWORD 10, gold:TOKEN 5, identifier 5, reference 25, setting 5 |
| 89 | 네트워크 / 키 파일 / OS | `wg0.conf` | 3 | 15 | 17 | 13 | gold:PRIVATE_KEY 12, gold:SECRET 5, public_key 10, reference 3 |
| 90 | 네트워크 / 키 파일 / OS | `*.ovpn` | 13 | 65 | 37 | 38 | gold:PASSWORD 10, gold:PRIVATE_KEY 10, gold:SECRET 17, public_key 10, reference 28 |
| 91 | 네트워크 / 키 파일 / OS | `ipsec.secrets` | 8 | 40 | 24 | 31 | gold:PASSWORD 21, gold:SECRET 3, hash 5, non_credential 5, reference 15, setting 6 |
| 92 | 네트워크 / 키 파일 / OS | `wpa_supplicant.conf` | 10 | 50 | 48 | 22 | gold:PASSWORD 31, gold:SECRET 17, hash 2, identifier 5, non_credential 5, reference 10 |
| 93 | 네트워크 / 키 파일 / OS | `id_rsa`, `id_ed25519` | 2 | 10 | 10 | 0 | gold:PRIVATE_KEY 10 |
| 94 | 네트워크 / 키 파일 / OS | `*.pem`, `*.key` | 5 | 25 | 25 | 2 | gold:PRIVATE_KEY 25, public_key 2 |
| 95 | 네트워크 / 키 파일 / OS | `*.p12`, `*.pfx` (바이너리, ASN.1 DER) | 5 | 25 | 20 | 5 | gold:PASSWORD 5, gold:PRIVATE_KEY 10, gold:SECRET 5, public_key 5 |
| 96 | 네트워크 / 키 파일 / OS | `*.jks` (바이너리) | 5 | 25 | 25 | 25 | gold:PASSWORD 25, identifier 15, setting 10 |
| 97 | 네트워크 / 키 파일 / OS | systemd 유닛 파일 | 7 | 35 | 18 | 20 | encrypted 5, gold:PASSWORD 6, gold:SECRET 5, gold:TOKEN 7, reference 15 |
| 98 | 네트워크 / 키 파일 / OS | `crontab` | 1 | 5 | 8 | 0 | gold:PASSWORD 3, gold:SECRET 3, gold:TOKEN 2 |
| 99 | 네트워크 / 키 파일 / OS | `supervisord.conf` | 5 | 25 | 25 | 5 | gold:PASSWORD 15, gold:SECRET 5, gold:TOKEN 5, hash 5 |
| 100 | 네트워크 / 키 파일 / OS | `sasl_passwd` (Postfix) | 1 | 5 | 7 | 0 | gold:ACCESS_KEY 2, gold:PASSWORD 5 |
| 101 | 네트워크 / 키 파일 / OS | `.msmtprc` | 3 | 15 | 5 | 10 | code 5, gold:PASSWORD 5, reference 5 |
| 102 | 네트워크 / 키 파일 / OS | `.fetchmailrc` | 2 | 10 | 5 | 5 | gold:PASSWORD 5, reference 5 |
| 103 | 네트워크 / 키 파일 / OS | `/etc/fstab` (cifs) | 4 | 20 | 15 | 15 | gold:PASSWORD 15, identifier 5, reference 5, setting 5 |
| 104 | 네트워크 / 키 파일 / OS | Samba/CIFS credentials 파일 | 2 | 10 | 5 | 10 | gold:PASSWORD 5, identifier 5, setting 5 |
