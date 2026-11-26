"""Part 1 catalog of the infra-config dataset: one entry per ### section of infra-config-secret-keys.md, one recipe per item.

build_infra_config.check_catalog holds this list against a parse of the spec: the section titles in order, the
item count of every section, and each recipe's anchor text inside the spec bullet it stands for.

A section has forms (file format, paths, heads and tails, quote styles); example v of an item uses form v % len(forms),
path v % len(paths), head v % len(heads), and so on. An item is (anchor, template) or (anchor, template, forms) with
forms replacing the section's for that item; a template is a string, or a list with one template per form.

Template syntax (build_infra_config.render):
  ‹name›     per-example context (infra_config_values.context): ‹app› ‹user› ‹host› ‹domain› ‹reg› ‹VAR› ‹var› ...;
             ‹q› is the example's quote style ('', " or ')
  «spec»     a labeled value: kind[:flavor][=arg][|mod...][@TYPE], alternatives cycled by variant with ¦ and
             arguments with ; (see infra_config_values.value). Modifiers: b64, json, esc, upper, xmlq, indent=N.
"""
from __future__ import annotations

import base64
import json


def F(fmt, path, head=("",), tail=("",), quotes=("",)):
    as_list = lambda x: [x] if isinstance(x, str) else list(x)  # noqa: E731
    return {"format": fmt, "path": as_list(path), "head": as_list(head), "tail": as_list(tail), "quotes": as_list(quotes)}


def S(title, forms, items):
    return {"title": title, "forms": forms if isinstance(forms, list) else [forms], "items": items}


YQ = ("", '"', "'", '"', "")  # YAML / dotenv quote styles by variant
SECTIONS = []
add = SECTIONS.append

# ==== 컨테이너 / 오케스트레이션 ====================================================================================

add(S("`.env` / `.env.production` / `.env.local`",
      F("dotenv", ["srv/{app}/.env", "srv/{app}/.env.production", "web/{app}/.env.local", "{app}/.env", "deploy/{app}/.env.production"],
        head=["# ‹app› service\nNODE_ENV=production\nPORT=8080\n", "APP_NAME=‹app›\nLOG_LEVEL=info\n\n",
              "# local overrides - do not commit\nDEBUG=false\n"], quotes=YQ),
      [("고정 스키마 없음", "‹VAR›=‹q›«secret»‹q›\nCACHE_TTL=300\n"),
       ("`<임의KEY>`", "‹VAR2›=‹q›«apikey¦pw¦secret»‹q›\nPRIVATE_KEY=\"«pem:pkcs8¦pem:rsa¦pem:ec¦pem:openssh¦pem:ed25519»\"\n"),
       ("`NEXT_PUBLIC_*`", "NEXT_PUBLIC_API_URL=‹q›«url=https://api.‹domain›/v1;https://‹app›.‹domain›/graphql;https://cdn.‹domain›»‹q›\n"
                          "NEXT_PUBLIC_FEATURE_FLAGS=‹q›«set=beta,new-checkout;search;none»‹q›\n"),
       ("`VITE_*`", "VITE_API_BASE=‹q›«url=https://‹app›.‹domain›/api;/api;https://api.‹domain›»‹q›\n"
                    "VITE_APP_TITLE=‹q›«set=‹app›-console;‹APP›-Admin;‹app›»‹q›\n"),
       ("`DB_PASSWORD` (Vite", "DB_HOST=‹host›\nDB_USER=‹user›\nDB_PASSWORD=‹q›«pw»‹q›\n"),
       ("`DOCKER_AUTH_CONFIG`", "DOCKER_AUTH_CONFIG='{\"auths\":{\"‹reg›\":{\"auth\":\"«b64up»\"}}}'\n")]))

CMP = "services:\n  ‹app›:\n    image: ‹reg›/‹app›:1.4.‹idx›\n"
add(S("`docker-compose.yml`",
      [F("yaml", ["{app}/docker-compose.yml", "deploy/compose.yaml"], head=["name: ‹app›\n", "# compose for ‹env›\n"], quotes=YQ),
       F("yaml", ["{app}/docker-compose.override.yml", "docker-compose.prod.yml"], head=["", "version: \"3.9\"\n"], quotes=YQ)],
      [("`services.*.environment`",
        [CMP + "    environment:\n      POSTGRES_PASSWORD: ‹q›«pw»‹q›\n      ‹VAR›: ‹q›«secret»‹q›\n      TZ: Asia/Seoul\n",
         CMP + "    environment:\n      - POSTGRES_PASSWORD=«pw»\n      - ‹VAR›=«secret»\n      - TZ=UTC\n"]),
       ("`services.*.env_file`", CMP + "    env_file:\n      - «path:env»\n"),
       ("`services.*.build.args`", "services:\n  ‹app›:\n    build:\n      context: .\n      args:\n        GIT_TOKEN: ‹q›«ghp¦glpat»‹q›\n        NODE_VERSION: \"20\"\n"),
       ("`services.*.build.secrets`", "services:\n  ‹app›:\n    build:\n      context: .\n      secrets:\n        - «secretname=npm_token;github_token;pip_conf;sentry_auth;netrc»\n"),
       ("`services.*.build.ssh`", "services:\n  ‹app›:\n    build:\n      context: .\n      ssh:\n        - «set=default»\n        - ‹org›=«path:ssh¦path:socket»\n"),
       ("`services.*.secrets`", CMP + "    secrets:\n      - source: «secretname»\n        target: «path=/run/secrets/‹app›_db_password;/run/secrets/api_key;/run/secrets/‹env›_token»\n        uid: \"1000\"\n        mode: 0400\n"),
       ("`secrets.<name>.file`", CMP + "    secrets:\n      - ‹app›_db_password\nsecrets:\n  ‹app›_db_password:\n    file: «path=./secrets/db_password.txt;./secrets/‹env›/db.txt;/opt/‹app›/secrets/db»\n"),
       ("`secrets.<name>.environment`", CMP + "    secrets:\n      - ‹app›_token\nsecrets:\n  ‹app›_token:\n    environment: «envname»\n"),
       ("`configs.<name>.content`", CMP + "    configs:\n      - source: ‹app›_conf\n        target: /etc/‹app›/app.ini\nconfigs:\n  ‹app›_conf:\n    content: |\n      [database]\n      host = ‹host›\n      user = ‹user›\n      password = «pw»\n"),
       ("`configs.<name>.file`", "configs:\n  nginx_conf:\n    file: «path=./nginx/nginx.conf;./conf/‹app›.conf»\n  ‹app›_settings:\n    environment: «envname=APP_SETTINGS;‹APP›_CONFIG»\n")]))

add(S("`Dockerfile`",
      F("dockerfile", ["{app}/Dockerfile", "docker/Dockerfile.prod", "build/{app}/Dockerfile"],
        head=["FROM node:20-alpine\nWORKDIR /app\n", "FROM python:3.12-slim AS build\nWORKDIR /src\n", "# syntax=docker/dockerfile:1.7\nFROM golang:1.22 AS builder\n"],
        tail=["COPY . .\nCMD [\"npm\", \"start\"]\n", "COPY . .\nRUN pip install -r requirements.txt\n", "COPY . .\nRUN go build ./...\n"], quotes=YQ),
      [("`ENV <key>=<value>`", "ENV ‹VAR›=‹q›«secret»‹q›\nENV DB_PASSWORD «pw»\n"),
       ("`ARG <name>[=<default>]`", "ARG ‹VAR›=‹q›«apikey¦pw¦token»‹q›\nARG BUILD_VERSION=1.2.‹idx›\n"),
       ("`RUN --mount=type=secret,id=<id>`", "RUN --mount=type=secret,id=«secretname=npmrc;github_token;aws;pip_index;sentry» make deps\n"),
       ("`RUN --mount=type=secret,target=<path>", "RUN --mount=type=secret,id=‹app›_token,env=«envname=API_TOKEN;GH_TOKEN» \\\n    --mount=type=secret,id=netrc,target=«path=/root/.netrc;/home/node/.netrc»,required=«set=true;false» \\\n    make release\n"),
       ("`RUN --mount=type=ssh`", "RUN --mount=type=ssh,id=«secretname=default;github;‹app›»,required=true git clone git@github.com:‹org›/‹app›.git\n"),
       ("`docker build --secret id=<id>", "# build: docker build --secret id=npmrc,src=«path=$HOME/.npmrc;./secrets/npmrc;/run/user/1000/npmrc» --secret id=gh,env=«envname=GH_TOKEN;GITHUB_TOKEN» .\n")]))

add(S("`~/.docker/config.json`",
      F("json", ["home/{user}/.docker/config.json", "root/.docker/config.json"],
        head=["{\n  \"currentContext\": \"default\",\n", "{\n  \"psFormat\": \"table {{.ID}}\\t{{.Names}}\",\n", "{\n"], tail="\n}\n"),
      [("`auths.<registry>.auth`", "  \"auths\": {\n    \"‹reg›\": {\n      \"auth\": \"«b64up»\"\n    }\n  }"),
       ("`auths.<registry>.username`", "  \"auths\": {\n    \"‹reg›\": {\n      \"username\": \"«user»\",\n      \"email\": \"‹email›\"\n    }\n  }"),
       ("`auths.<registry>.password`", "  \"auths\": {\n    \"‹reg›\": {\n      \"username\": \"‹user›\",\n      \"password\": \"«pw»\"\n    }\n  }"),
       ("`auths.<registry>.identitytoken`", "  \"auths\": {\n    \"‹reg›\": {\n      \"identitytoken\": \"«jwt¦token»\"\n    }\n  }"),
       ("`auths.<registry>.registrytoken`", "  \"auths\": {\n    \"‹reg›\": {\n      \"registrytoken\": \"«jwt¦token»\"\n    }\n  }"),
       ("`credsStore`", "  \"auths\": {\n    \"‹reg›\": {}\n  },\n  \"credsStore\": \"«set=desktop;osxkeychain;pass;secretservice;wincred»\""),
       ("`credHelpers.<registry>`", "  \"credHelpers\": {\n    \"‹reg›\": \"«set=ecr-login;gcloud;acr-env;ecr-login;gcr»\"\n  }"),
       ("`HttpHeaders.<헤더명>`", "  \"HttpHeaders\": {\n    \"User-Agent\": \"Docker-Client/24.0.7 (linux)\",\n    \"Authorization\": \"Bearer «token¦jwt»\"\n  }"),
       ("`proxies.<host>.httpProxy`", "  \"proxies\": {\n    \"default\": {\n      \"httpProxy\": \"http://‹user›:«pw»@proxy.‹domain›:3128\",\n      \"httpsProxy\": \"«url=http://proxy.‹domain›:3128;http://10.0.0.1:8080»\",\n      \"noProxy\": \"localhost,127.0.0.1\"\n    }\n  }")]))

K8S = ("apiVersion: v1\nkind: Secret\nmetadata:\n  name: ‹app›-secret\n  namespace: ‹env›\n",
       "---\napiVersion: v1\nkind: Secret\nmetadata:\n  name: ‹app›-‹env›\n  labels:\n    app: ‹app›\n")
K8S_FORMS = [F("yaml", ["k8s/{app}-secret.yaml", "manifests/{app}/secrets.yml", "deploy/{env}/secret.yaml"], head=K8S[0], quotes=YQ),
             F("yaml", ["deploy/{env}/{app}-secret.yaml", "k8s/base/secret.yaml"], head=K8S[1], quotes=YQ)]
SA = "  annotations:\n    kubernetes.io/service-account.name: ‹app›-sa\ntype: kubernetes.io/service-account-token\n"
add(S("Kubernetes Secret 매니페스트", K8S_FORMS,
      [("`data.<key>`", "type: Opaque\ndata:\n  db-password: «pw|b64»\n  api-key: «apikey|b64»\n"),
       ("`stringData.<key>`", "type: Opaque\nstringData:\n  ‹VAR›: ‹q›«secret»‹q›\n  DATABASE_URL: ‹q›postgres://‹user›:«pw»@‹host›:5432/‹db›‹q›\n"),
       ("`type: kubernetes.io/basic-auth`", ["type: kubernetes.io/basic-auth\nstringData:\n  username: «user»\n  password: ‹q›«pw¦pw¦token»‹q›\n",
                                            "type: kubernetes.io/basic-auth\ndata:\n  username: «user|b64»\n  password: «pw|b64»\n"]),
       ("`type: kubernetes.io/ssh-auth`", ["type: kubernetes.io/ssh-auth\ndata:\n  ssh-privatekey: «pem:openssh|b64¦pem:rsa|b64»\n",
                                          "type: kubernetes.io/ssh-auth\nstringData:\n  ssh-privatekey: |\n    «pem:openssh|indent=4¦pem:rsa|indent=4»\n"]),
       ("`type: kubernetes.io/tls`", "type: kubernetes.io/tls\ndata:\n  tls.crt: «pubcert|b64»\n  tls.key: «pem:rsa|b64¦pem:ec|b64¦pem:pkcs8|b64»\n"),
       ("`type: kubernetes.io/dockerconfigjson`", "type: kubernetes.io/dockerconfigjson\ndata:\n  .dockerconfigjson: «dockercfg»\n"),
       ("`type: kubernetes.io/dockercfg`", "type: kubernetes.io/dockercfg\ndata:\n  .dockercfg: «dockercfg:old»\n"),
       ("`type: kubernetes.io/service-account-token` → `token`", SA + "data:\n  token: «jwt|b64»\n"),
       ("`type: kubernetes.io/service-account-token` → `ca.crt`", SA + "data:\n  ca.crt: «pubcert|b64»\n"),
       ("`token-id`(6자)", ["type: bootstrap.kubernetes.io/token\nstringData:\n  token-id: «id:tokenid»\n  token-secret: «bootsecret»\n  usage-bootstrap-authentication: \"true\"\n",
                          "type: bootstrap.kubernetes.io/token\ndata:\n  token-id: «id:tokenid|b64»\n  token-secret: «bootsecret|b64»\n"]),
       ("`auth-extra-groups`", "type: bootstrap.kubernetes.io/token\nstringData:\n  auth-extra-groups: «set=system:bootstrappers:kubeadm:default-node-token;system:bootstrappers:worker»\n"
                               "  usage-bootstrap-authentication: «set=\"true\";\"false\"»\n  usage-bootstrap-signing: «set=\"true\"»\n"),
       ("`type: Opaque`", ["type: Opaque\nstringData:\n  config.json: |\n    {\"‹app›\": {\"endpoint\": \"https://‹app›.‹domain›\", \"apiKey\": \"«apikey»\"}}\n",
                          "type: Opaque\ndata:\n  ‹var›: «secret|b64»\n"])]))

add(S("Kubernetes ConfigMap",
      F("yaml", ["k8s/{app}-configmap.yaml", "deploy/{env}/configmap.yml"],
        head=["apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: ‹app›-config\n", "kind: ConfigMap\napiVersion: v1\nmetadata:\n  name: ‹app›\n  namespace: ‹env›\n"], quotes=YQ),
      [("`data.<key>`", "data:\n  LOG_LEVEL: info\n  ‹VAR›: ‹q›«secret¦apikey¦pw»‹q›\n  FEATURE_FLAGS: «set=search,checkout;beta;none»\n"),
       ("`binaryData.<key>`", "binaryData:\n  ca-bundle.crt: «pubcert|b64»\n  logo.png: «blob»\n")]))

KUBE = ("apiVersion: v1\nkind: Config\ncurrent-context: ‹user›@‹app›-‹env›\nclusters:\n- name: ‹app›-‹env›\n  cluster:\n    server: https://‹ip›:6443\n",
        "apiVersion: v1\nkind: Config\npreferences: {}\nclusters:\n- cluster:\n    server: https://k8s.‹domain›\n")
KU = ("    certificate-authority: /etc/kubernetes/pki/ca.crt\ncontexts:\n- name: ‹user›@‹app›-‹env›\n  context:\n    cluster: ‹app›-‹env›\n"
      "    user: ‹user›\nusers:\n- name: ‹user›\n  user:\n")
OIDC = KU + "    auth-provider:\n      name: oidc\n      config:\n        idp-issuer-url: https://sso.‹domain›/realms/‹org›\n        client-id: kubernetes\n"
add(S("`~/.kube/config`", F("yaml", ["home/{user}/.kube/config", "root/.kube/config", "home/{user}/.kube/{app}-{env}.yaml"], head=KUBE, quotes=YQ),
      [("`users[].user.token`", KU + "    token: «jwt¦token»\n"),
       ("`users[].user.tokenFile`", KU + "    tokenFile: «path:token»\n"),
       ("`users[].user.client-key-data`", KU + "    client-key-data: «pem:rsa|b64¦pem:ec|b64»\n"),
       ("`users[].user.client-key`", KU + "    client-certificate: /etc/kubernetes/pki/‹user›.crt\n    client-key: «path:key»\n"),
       ("`users[].user.client-certificate-data`", KU + "    client-certificate-data: «pubcert|b64»\n"),
       ("`users[].user.username`", KU + "    username: «user»\n"),
       ("`users[].user.password`", KU + "    username: ‹user›\n    password: ‹q›«pw»‹q›\n"),
       ("`users[].user.auth-provider.config.client-secret`", OIDC + "        client-secret: «secret¦azsecret»\n"),
       ("`users[].user.auth-provider.config.id-token`", OIDC + "        id-token: «jwt»\n"),
       ("`users[].user.auth-provider.config.refresh-token`", OIDC + "        refresh-token: «token»\n"),
       ("`users[].user.auth-provider.config.<기타>`", KU + "    auth-provider:\n      name: oidc\n      config:\n        idp-issuer-url: «url=https://sso.‹domain›/realms/‹org›;https://accounts.google.com»\n"
                                                    "        client-id: «id=kubernetes;‹app›-cli»\n        extra-scopes: «set=groups;email,groups»\n        idp-certificate-authority: «path:cert»\n"),
       ("`users[].user.exec.env[].value`", KU + "    exec:\n      apiVersion: client.authentication.k8s.io/v1beta1\n      command: ‹app›-auth\n      env:\n      - name: ‹VAR›\n        value: ‹q›«secret¦token»‹q›\n"),
       ("`users[].user.exec.args[]`", KU + "    exec:\n      apiVersion: client.authentication.k8s.io/v1beta1\n      command: kubectl-oidc\n      args:\n      - get-token\n      - --token\n      - «token¦ghp»\n"),
       ("`users[].user.as`", KU + "    token: ${KUBE_TOKEN}\n    as: «user»\n    as-uid: «id=1001;2002;4711»\n    as-groups:\n    - «set=system:masters;developers;sre»\n"),
       ("`clusters[].cluster.proxy-url`", "    proxy-url: http://‹user›:«pw»@proxy.‹domain›:3128\nusers:\n- name: ‹user›\n  user:\n    client-certificate: /etc/kubernetes/pki/‹user›.crt\n")]))

HELM = ("# values for ‹app›\nimage:\n  repository: ‹reg›/‹app›\n  tag: \"1.‹idx›.0\"\n", "global:\n  storageClass: gp3\nprimary:\n  persistence:\n    size: 20Gi\n")
add(S("Helm `values.yaml`", F("yaml", ["charts/{app}/values.yaml", "helm/{env}/values.yaml", "values-{env}.yaml"], head=HELM, quotes=YQ),
      [("고정 스키마 없음", "‹app›:\n  apiKey: ‹q›«apikey»‹q›\n  replicas: 2\n"),
       ("`auth.postgresPassword`", "auth:\n  postgresPassword: ‹q›«pw»‹q›\n"),
       ("`auth.password`", "auth:\n  username: ‹user›\n  password: ‹q›«pw»‹q›\n  database: ‹db›\n"),
       ("`auth.replicationPassword`", "architecture: replication\nauth:\n  replicationUsername: repl_user\n  replicationPassword: ‹q›«pw»‹q›\n"),
       ("`auth.metricsPassword`", "metrics:\n  enabled: true\nauth:\n  metricsPassword: ‹q›«pw»‹q›\n"),
       ("`auth.username`", "auth:\n  username: «user»\n  database: «set=‹db›;app;‹app›»\n"),
       ("`auth.existingSecret`", "auth:\n  existingSecret: «secretname»\n"),
       ("`auth.secretKeys.adminPasswordKey`", "auth:\n  existingSecret: ‹app›-pg\n  secretKeys:\n    adminPasswordKey: «secretname=postgres-password;admin-password»\n"
                                              "    userPasswordKey: «secretname=password;user-password»\n    replicationPasswordKey: «secretname=replication-password»\n"),
       ("`global.postgresql.auth.postgresPassword`", "global:\n  postgresql:\n    auth:\n      postgresPassword: ‹q›«pw»‹q›\n      password: ‹q›«pw»‹q›\n")]))

KUST = ("apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\nnamespace: ‹env›\nresources:\n- deployment.yaml\n",
        "resources:\n- ../../base\nnamePrefix: ‹env›-\n")
add(S("`kustomization.yaml`", F("yaml", ["overlays/{env}/kustomization.yaml", "k8s/{app}/kustomization.yml"], head=KUST),
      [("`secretGenerator[].literals[]`", "secretGenerator:\n- name: ‹app›-secrets\n  literals:\n  - DB_PASSWORD=«pw»\n  - ‹VAR›=«secret»\n"),
       ("`secretGenerator[].files[]`", "secretGenerator:\n- name: ‹app›-tls\n  files:\n  - «path=secrets/tls.key;certs/‹env›.key»\n  - ca.crt=«path=certs/ca.crt;secrets/ca.pem»\n"),
       ("`secretGenerator[].envs[]`", "secretGenerator:\n- name: ‹app›-env\n  envs:\n  - «path:env»\n"),
       ("`secretGenerator[].env`", "secretGenerator:\n- name: ‹app›-env\n  env: «path:env»\n"),
       ("`secretGenerator[].type`", "secretGenerator:\n- name: ‹app›-tls\n  type: «set=kubernetes.io/tls;Opaque»\n  files:\n  - tls.crt=certs/server.crt\n  - tls.key=certs/server.key\n"),
       ("`secretGenerator[].name`", "secretGenerator:\n- name: «set=‹app›-secrets;‹app›»\n  namespace: «set=‹env›»\n  behavior: «set=merge;replace;create»\n  options:\n    disableNameSuffixHash: true\n  literals:\n  - LOG_LEVEL=debug\n"),
       ("`configMapGenerator[].literals[]`", "configMapGenerator:\n- name: ‹app›-config\n  literals:\n  - SMTP_PASSWORD=«pw»\n  - LOG_LEVEL=«set=info;debug»\n  files:\n  - «path=config/app.properties;config/‹app›.yaml»\n")]))

# ==== IaC ===========================================================================================================

TF = (F("hcl", ["infra/{app}/main.tf", "terraform/{env}/providers.tf", "modules/{app}/main.tf"],
        head=["terraform {\n  required_version = \">= 1.5\"\n}\n\n", "# ‹app› (‹env›)\n", ""]),
      F("hcl", ["infra/{env}/{app}.tf", "stacks/{app}/providers.tf"], head=["locals {\n  env = \"‹env›\"\n}\n\n", ""]))
AZ = "provider \"azurerm\" {\n  features {}\n  subscription_id = \"‹account›\"\n"
add(S("`*.tf`", list(TF),
      [("`provider \"aws\" { access_key }`", "provider \"aws\" {\n  region     = \"‹region›\"\n  access_key = \"«akid»\"\n}\n"),
       ("`provider \"aws\" { secret_key }`", "provider \"aws\" {\n  region     = \"‹region›\"\n  secret_key = \"«awssk»\"\n}\n"),
       ("`provider \"aws\" { token }`", "provider \"aws\" {\n  region = \"‹region›\"\n  token  = \"«awsst»\"\n}\n"),
       ("`provider \"azurerm\" { client_secret }`", AZ + "  client_secret   = \"«azsecret»\"\n}\n"),
       ("`provider \"azurerm\" { client_certificate_password }`", AZ + "  client_certificate_path     = \"certs/sp.pfx\"\n  client_certificate_password = \"«pw»\"\n}\n"),
       ("`provider \"azurerm\" { client_certificate }`", AZ + "  client_certificate = \"«p12»\"\n}\n"),
       ("`provider \"azurerm\" { oidc_token }`", AZ + "  use_oidc   = true\n  oidc_token = \"«jwt»\"\n}\n"),
       ("`provider \"azurerm\" { oidc_request_token }`", AZ + "  use_oidc           = true\n  oidc_request_url   = \"https://pipelines.‹domain›/oidc\"\n  oidc_request_token = \"«token»\"\n}\n"),
       ("`provider \"google\" { credentials }`", ["provider \"google\" {\n  project     = \"‹project›\"\n  credentials = file(\"«path:json»\")\n}\n",
                                                 "provider \"google\" {\n  project     = \"‹project›\"\n  credentials = <<EOF\n{\"type\": \"service_account\", \"project_id\": \"‹project›\", \"private_key\": \"«pem:pkcs8|json»\\n\"}\nEOF\n}\n"]),
       ("`provider \"google\" { access_token }`", "provider \"google\" {\n  project      = \"‹project›\"\n  access_token = \"«ya29»\"\n}\n"),
       ("`provider \"google\" { external_credentials.identity_token }`", "provider \"google\" {\n  external_credentials {\n    audience              = \"//iam.googleapis.com/projects/‹account›/locations/global/workloadIdentityPools/ci/providers/gh\"\n"
                                                                       "    service_account_email = \"‹app›@‹project›.iam.gserviceaccount.com\"\n    identity_token        = \"«jwt»\"\n  }\n}\n"),
       ("`resource \"aws_db_instance\" { password }`", "resource \"aws_db_instance\" \"‹app›\" {\n  engine   = \"postgres\"\n  username = \"‹user›\"\n  password = \"«pw»\"\n}\n"),
       ("`resource \"aws_db_instance\" { password_wo }`", "resource \"aws_db_instance\" \"‹app›\" {\n  engine              = \"mysql\"\n  password_wo         = \"«pw»\"\n  password_wo_version = 1\n}\n"),
       ("`variable \"<name>\" { default }`", "variable \"‹var›\" {\n  type    = string\n  default = \"«secret¦pw¦apikey»\"\n}\n"),
       ("`variable \"<name>\" { sensitive }`", "variable \"‹var›\" {\n  type      = string\n  sensitive = «set=true»\n}\n"),
       ("`variable \"<name>\" { ephemeral }`", "variable \"‹var›\" {\n  type      = string\n  ephemeral = «set=true»\n}\n")]))

add(S("`terraform.tfvars`, `*.auto.tfvars`",
      [F("hcl", ["infra/{env}/terraform.tfvars", "terraform/{app}.auto.tfvars", "envs/{env}.auto.tfvars"], head=["# ‹env›\n", ""]),
       F("json", ["infra/{env}/terraform.tfvars.json", "terraform/{app}.auto.tfvars.json"])],
      [("고정 key 없음", ["region      = \"‹region›\"\n‹var› = \"«secret¦apikey»\"\ndb_password = \"«pw»\"\n",
                       "{\n  \"region\": \"‹region›\",\n  \"‹var›\": \"«secret¦apikey»\",\n  \"db_password\": \"«pw»\"\n}\n"])]))

PRIVATE = base64.b64encode(json.dumps({"e2bfb730-ecaa-11e6-8f88-34363bc7c4c0": {"create": 600000000000}, "schema_version": "1"},
                                      separators=(",", ":")).encode()).decode()
RES = ("  \"resources\": [\n    {\n      \"mode\": \"managed\",\n      \"type\": \"%s\",\n      \"name\": \"‹app›\",\n"
       "      \"provider\": \"provider[\\\"registry.terraform.io/hashicorp/aws\\\"]\",\n      \"instances\": [\n        {\n%s\n        }\n      ]\n    }\n  ]")
add(S("`terraform.tfstate`", F("json", ["infra/{env}/terraform.tfstate", "terraform.tfstate", "state/{app}.tfstate"],
                               head=["{\n  \"version\": 4,\n  \"terraform_version\": \"1.‹idx›.2\",\n  \"serial\": 1‹idx›,\n",
                                     "{\n  \"version\": 4,\n  \"terraform_version\": \"1.9.‹idx›\",\n"], tail="\n}\n"),
      [("`resources[].instances[].attributes`", RES % ("aws_db_instance", "          \"schema_version\": 2,\n          \"attributes\": {\n            \"username\": \"‹user›\",\n"
                                                                        "            \"password\": \"«pw»\",\n            \"endpoint\": \"‹app›.‹region›.rds.amazonaws.com:5432\"\n          }")),
       ("`resources[].instances[].attributes_flat`", RES % ("aws_iam_access_key", "          \"attributes_flat\": {\n            \"id\": \"«akid»\",\n            \"secret\": \"«awssk»\",\n            \"user\": \"‹user›\"\n          }")),
       ("`resources[].instances[].sensitive_attributes`", RES % ("aws_db_instance", "          \"sensitive_attributes\": [\n            [\n              {\n                \"type\": \"get_attr\",\n"
                                                                              "                \"value\": \"«secretname=password;master_password»\"\n              }\n            ]\n          ]")),
       ("`resources[].instances[].private`", RES % ("aws_instance", "          \"private\": \"«set=" + PRIVATE + "»\"")),
       ("`outputs.<name>.value`", "  \"outputs\": {\n    \"db_password\": {\n      \"value\": \"«pw»\",\n      \"type\": \"string\",\n      \"sensitive\": true\n    }\n  }"),
       ("`outputs.<name>.sensitive`", "  \"outputs\": {\n    \"endpoint\": {\n      \"value\": \"‹app›.‹domain›\",\n      \"type\": \"string\",\n      \"sensitive\": «set=true;false»\n    }\n  }")]))

TFRC = [F("hcl", ["home/{user}/.terraformrc", "root/.terraformrc"], head=["plugin_cache_dir = \"$HOME/.terraform.d/plugin-cache\"\n\n", ""]),
        F("json", ["home/{user}/.terraform.d/credentials.tfrc.json"])]
add(S("`credentials.tfrc.json`, `.terraformrc`", TFRC,
      [("`credentials \"<host>\" { token }`", ["credentials \"app.terraform.io\" {\n  token = \"«tfc»\"\n}\n",
                                              "{\n  \"credentials\": {\n    \"tfe.‹domain›\": {\n      \"token\": \"«tfc»\"\n    }\n  }\n}\n"]),
       ("`credentials.tfrc.json`의 `credentials.", ["credentials \"tfe.‹domain›\" {\n  token = \"«tfc»\"\n}\n",
                                                  "{\n  \"credentials\": {\n    \"app.terraform.io\": {\n      \"token\": \"«tfc»\"\n    }\n  }\n}\n"]),
       ("`credentials_helper \"<name>\" { args }`", "credentials_helper \"«set=vault;keychain;‹org›»\" {\n  args = [\"--vault-addr=https://vault.‹domain›\", \"«set=-v;--debug;--profile=‹env›»\"]\n}\n", [TFRC[0]])]))

add(S("`Pulumi.<stack>.yaml`", F("yaml", ["infra/Pulumi.{env}.yaml", "Pulumi.{env}.yaml", "stacks/{app}/Pulumi.{env}.yaml"], quotes=YQ),
      [("`config.<ns>:<key>.secure`", "config:\n  aws:region: ‹region›\n  ‹app›:dbPassword:\n    secure: «enc:pulumi»\n"),
       ("`config.<ns>:<key>` (평문)", "config:\n  aws:region: ‹region›\n  ‹app›:apiToken: ‹q›«token¦apikey»‹q›\n  ‹app›:replicas: \"3\"\n"),
       ("`encryptionsalt`", "encryptionsalt: «enc:pulumi»\nconfig:\n  ‹app›:env: ‹env›\n"),
       ("`encryptedkey`", "secretsprovider: awskms://alias/‹app›-pulumi?region=‹region›\nencryptedkey: «enc:kms»\n"),
       ("`secretsprovider`", "secretsprovider: «set=awskms://alias/‹app›-pulumi?region=‹region›;gcpkms://projects/‹project›/locations/global/keyRings/pulumi/cryptoKeys/‹env›;hashivault://‹app›;passphrase»\n")]))

add(S("CloudFormation 템플릿", F("yaml", ["cfn/{app}.yaml", "templates/{app}-stack.yml", "cloudformation/{env}.yaml"],
                                head=["AWSTemplateFormatVersion: \"2010-09-09\"\nDescription: ‹app› ‹env› stack\n", "AWSTemplateFormatVersion: '2010-09-09'\n"], quotes=YQ),
      [("`Parameters.<name>.Default`", "Parameters:\n  DBPassword:\n    Type: String\n    NoEcho: true\n    Default: ‹q›«pw»‹q›\n"),
       ("`Parameters.<name>.NoEcho`", "Parameters:\n  ApiKey:\n    Type: String\n    NoEcho: «set=true;'true'»\n"),
       ("`{{resolve:ssm-secure:", "Resources:\n  Database:\n    Type: AWS::RDS::DBInstance\n    Properties:\n      Engine: postgres\n"
                                 "      MasterUserPassword: '«ref={{resolve:secretsmanager:%n:SecretString:password}};{{resolve:ssm-secure:/‹env›/‹app›/db-password:1}}»'\n"),
       ("`AWS::RDS::DBInstance.Properties.MasterUserPassword`", "Resources:\n  Database:\n    Type: AWS::RDS::DBInstance\n    Properties:\n      Engine: mysql\n      MasterUsername: ‹user›\n      MasterUserPassword: ‹q›«pw»‹q›\n")]))

ANS = [F("ini", ["inventory/hosts", "inventory/{env}.ini", "hosts"], head=["# ‹env› inventory\n", ""]),
       F("yaml", ["group_vars/{app}.yml", "host_vars/{host}.yml"], head=["---\n"], quotes=YQ)]
add(S("Ansible inventory/hosts, `group_vars/`, `host_vars/`", ANS,
      [("`ansible_password`", ["[‹app›]\n‹host› ansible_host=‹ip› ansible_user=‹user› ansible_password=«pw»\n",
                               "ansible_user: ‹user›\nansible_ssh_pass: ‹q›«pw»‹q›\n"]),
       ("`ansible_become_password`", ["[‹app›:vars]\nansible_become=true\nansible_become_pass=«pw»\n",
                                      "ansible_become: true\nansible_become_password: ‹q›«pw»‹q›\n"]),
       ("`ansible_ssh_private_key_file`", ["[‹app›]\n‹host› ansible_host=‹ip› ansible_ssh_private_key_file=«path:ssh»\n",
                                           "ansible_ssh_private_key_file: «path:ssh»\n"]),
       ("vault 관련", "‹app›_db_user: ‹user›\nvault_‹app›_db_password: !vault |\n          «enc:vault|indent=10»\n", [ANS[1]])]))

PKR = ("packer {\n  required_plugins {\n    amazon = {\n      version = \">= 1.2.8\"\n      source  = \"github.com/hashicorp/amazon\"\n    }\n  }\n}\n\n", "")
add(S("`*.pkr.hcl` (Packer)", F("hcl", ["packer/{app}.pkr.hcl", "images/{app}/build.pkr.hcl"], head=PKR),
      [("`ssh_password`", "source \"qemu\" \"‹app›\" {\n  ssh_username = \"‹user›\"\n  ssh_password = \"«pw»\"\n}\n"),
       ("`ssh_private_key_file`", "source \"amazon-ebs\" \"‹app›\" {\n  ssh_username         = \"ubuntu\"\n  ssh_private_key_file = \"«path:ssh»\"\n}\n"),
       ("`ssh_bastion_password`", "source \"amazon-ebs\" \"‹app›\" {\n  ssh_bastion_host     = \"bastion.‹domain›\"\n  ssh_bastion_username = \"‹user›\"\n"
                                  "  ssh_bastion_password = \"«pw»\"\n  ssh_bastion_private_key_file = \"«path:ssh»\"\n}\n"),
       ("`ssh_proxy_password`", "source \"vsphere-iso\" \"‹app›\" {\n  ssh_proxy_host     = \"proxy.‹domain›\"\n  ssh_proxy_username = \"‹user›\"\n  ssh_proxy_password = \"«pw»\"\n}\n"),
       ("`winrm_password`", "source \"azure-arm\" \"win\" {\n  communicator   = \"winrm\"\n  winrm_username = \"packer\"\n  winrm_password = \"«pw»\"\n}\n"),
       ("amazon builder `access_key`", "source \"amazon-ebs\" \"‹app›\" {\n  region     = \"‹region›\"\n  access_key = \"«akid»\"\n  secret_key = \"«awssk»\"\n"
                                       "  token      = \"«awsst»\"\n  mfa_code   = \"«otp»\"\n}\n")]))

add(S("`Vagrantfile`", F("ruby", ["{app}/Vagrantfile", "vagrant/{env}/Vagrantfile"],
                         head=["Vagrant.configure(\"2\") do |config|\n  config.vm.box = \"ubuntu/jammy64\"\n", "# -*- mode: ruby -*-\nVagrant.configure(\"2\") do |config|\n  config.vm.hostname = \"‹host›\"\n"],
                         tail="end\n", quotes=['"', "'"]),
      [("`config.ssh.password`", "  config.ssh.username = ‹q›‹user›‹q›\n  config.ssh.password = ‹q›«pw»‹q›\n"),
       ("`config.ssh.private_key_path`", "  config.ssh.private_key_path = [‹q›«path:ssh»‹q›, \"~/.vagrant.d/insecure_private_key\"]\n"),
       ("`config.winrm.password`", "  config.vm.communicator = \"winrm\"\n  config.winrm.username = ‹q›vagrant‹q›\n  config.winrm.password = ‹q›«pw»‹q›\n"),
       ("vagrant-aws 플러그인", "  config.vm.provider :aws do |aws, override|\n    aws.access_key_id = ‹q›«akid»‹q›\n    aws.secret_access_key = ‹q›«awssk»‹q›\n"
                              "    aws.session_token = ‹q›«awsst»‹q›\n    override.ssh.private_key_path = ‹q›«path:ssh»‹q›\n  end\n")]))

add(S("`knife.rb` (Chef, config.rb와 동일 설정)", F("ruby", [".chef/knife.rb", "chef-repo/.chef/config.rb", "home/{user}/.chef/knife.rb"],
                                                  head=["current_dir = File.dirname(__FILE__)\nlog_level :info\nnode_name \"‹user›\"\nchef_server_url \"https://chef.‹domain›/organizations/‹org›\"\n",
                                                        "node_name 'ws-‹user›'\nchef_server_url 'https://chef.‹domain›/organizations/‹org›'\n"], quotes=['"', "'"]),
      [("`client_key`", "client_key ‹q›«path=#{current_dir}/‹user›.pem;/etc/chef/client.pem;~/.chef/‹user›.pem»‹q›\n"),
       ("`validation_key`", "validation_client_name ‹q›‹org›-validator‹q›\nvalidation_key ‹q›«path=/etc/chef/validation.pem;#{current_dir}/‹org›-validator.pem»‹q›\n"),
       ("`knife[:aws_access_key_id]`", "knife[:aws_access_key_id] = ‹q›«akid»‹q›\nknife[:aws_secret_access_key] = ‹q›«awssk»‹q›\nknife[:aws_session_token] = ‹q›«awsst»‹q›\n"),
       ("`knife[:ssh_password]`", "knife[:ssh_user] = ‹q›‹user›‹q›\nknife[:ssh_password] = ‹q›«pw»‹q›\nknife[:use_sudo_password] = «set=true»\nknife[:user_password] = ‹q›«pw»‹q›\n"),
       ("`knife[:secret]`", "knife[:secret] = ‹q›«secret»‹q›\nknife[:secret_file] = ‹q›«path=/etc/chef/encrypted_data_bag_secret;#{current_dir}/data_bag_key»‹q›\n"),
       ("`knife[:client_key]`", "knife[:client_key] = ‹q›«path:key»‹q›\nknife[:validation_key] = ‹q›«path=/etc/chef/validation.pem»‹q›\n")]))

HIERA = F("yaml", ["hiera.yaml", "environments/{env}/hiera.yaml"],
          head=["---\nversion: 5\ndefaults:\n  datadir: data\n  data_hash: yaml_data\nhierarchy:\n", "version: 5\nhierarchy:\n"])
EY = "  - name: \"Secret data\"\n    lookup_key: eyaml_lookup_key\n    paths:\n      - \"secrets/%{trusted.certname}.eyaml\"\n      - \"common.eyaml\"\n    options:\n"
add(S("Puppet Hiera yaml", HIERA,
      [("`hiera.yaml`의 `hierarchy[].options.pkcs7_private_key`", EY + "      pkcs7_private_key: «path=/etc/puppetlabs/puppet/eyaml/private_key.pkcs7.pem;/etc/puppetlabs/puppet/keys/private_key.pkcs7.pem»\n"
                                                              "      pkcs7_public_key: /etc/puppetlabs/puppet/eyaml/public_key.pkcs7.pem\n"),
       ("`hierarchy[].options.pkcs7_private_key_env_var`", EY + "      pkcs7_private_key_env_var: «envname=EYAML_PRIVATE_KEY;PUPPET_EYAML_PRIVKEY»\n      pkcs7_public_key_env_var: EYAML_PUBLIC_KEY\n"),
       ("`hierarchy[].options.pkcs7_public_key`", EY + "      pkcs7_public_key: «path=/etc/puppetlabs/puppet/eyaml/public_key.pkcs7.pem;/etc/puppetlabs/puppet/keys/public_key.pkcs7.pem»\n"
                                                     "      pkcs7_public_key_env_var: «envname=EYAML_PUBLIC_KEY»\n"),
       ("`hierarchy[].options.gpg_gnupghome`", EY + "      gpg_gnupghome: «path:dir»\n      encrypt_method: «set=gpg;pkcs7»\n"),
       ("참고: `lookup_options`가 아니라", "  - name: \"Encrypted\"\n    lookup_key: «set=eyaml_lookup_key»\n    path: \"secrets.eyaml\"\n    options:\n      pkcs7_private_key: /etc/puppetlabs/puppet/eyaml/private_key.pkcs7.pem\n"),
       ("데이터 파일(.yaml/.eyaml)은 고정 key 없음", "---\n‹app›::db_password: «enc:eyaml»\n‹app›::admin_password: ‹q›«pw»‹q›\n‹app›::port: 8443\n",
        [F("yaml", ["data/common.eyaml", "data/nodes/{host}.yaml", "environments/{env}/data/secrets.eyaml"], quotes=YQ)])]))

# ==== CI/CD =========================================================================================================

GHA = ("name: ‹app›-ci\non:\n  push:\n    branches: [main]\n", "name: deploy\non:\n  workflow_dispatch:\n  release:\n    types: [published]\n")
GHF = F("yaml", [".github/workflows/ci.yml", ".github/workflows/deploy.yml", ".github/workflows/release.yaml"], head=GHA, quotes=YQ)
SEC = "ref=${{ secrets.%s }}"
add(S("`.github/workflows/*.yml`", GHF,
      [("`env.<VAR>` / `jobs.<id>.env.<VAR>`", "env:\n  ‹VAR›: ‹q›«secret¦apikey¦token»‹q›\n  AWS_REGION: ‹region›\njobs:\n  build:\n    runs-on: ubuntu-latest\n"
                                             "    env:\n      DB_PASSWORD: «pw¦" + SEC + "¦pw¦pw¦" + SEC + "»\n    steps:\n      - uses: actions/checkout@v4\n"),
       ("`jobs.<id>.steps[].with.<input>`", "jobs:\n  push:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: docker/login-action@v3\n        with:\n          registry: ghcr.io\n"
                                           "          username: ‹user›\n          password: «ghp¦ref=${{ secrets.GITHUB_TOKEN }}¦pw¦ghp¦pw»\n"),
       ("`jobs.<id>.container.credentials.username`", "jobs:\n  test:\n    runs-on: ubuntu-latest\n    container:\n      image: ‹reg›/‹app›-ci:latest\n      credentials:\n"
                                                     "        username: «user»\n        password: «pw¦" + SEC + "»\n"),
       ("`jobs.<id>.services.<service_id>.credentials.username`", "jobs:\n  test:\n    runs-on: ubuntu-latest\n    services:\n      db:\n        image: ‹reg›/postgres:16\n"
                                                                 "        credentials:\n          username: «user»\n          password: «pw»\n"),
       ("`jobs.<id>.services.<service_id>.env.<VAR>`", "jobs:\n  test:\n    runs-on: ubuntu-latest\n    services:\n      mysql:\n        image: mysql:8.4\n        env:\n"
                                                      "          MYSQL_ROOT_PASSWORD: ‹q›«pw»‹q›\n          MYSQL_DATABASE: ‹db›\n"),
       ("`jobs.<id>.secrets.<secret_id>`", "jobs:\n  call-deploy:\n    uses: ‹org›/workflows/.github/workflows/deploy.yml@main\n    secrets:\n"
                                          "      registry-token: «" + SEC + "¦ghp¦" + SEC + "¦token¦" + SEC + "»\n"),
       ("`jobs.<id>.secrets: inherit`", "jobs:\n  call-release:\n    uses: ./.github/workflows/release-reusable.yml\n    secrets: «set=inherit»\n"),
       ("`on.workflow_call.secrets.<secret_id>`", "name: reusable-deploy\non:\n  workflow_call:\n    secrets:\n      ‹var›:\n        description: «set=Token used to push images;Registry password;Deploy key»\n"
                                                  "        required: «set=true;false»\njobs:\n  deploy:\n    runs-on: ubuntu-latest\n    steps:\n      - run: ./deploy.sh\n",
        [F("yaml", [".github/workflows/reusable-deploy.yml", ".github/workflows/_deploy.yaml"])])]))

GL = F("yaml", [".gitlab-ci.yml", "ci/{app}.gitlab-ci.yml"], head=["stages:\n  - build\n  - deploy\n", "default:\n  image: alpine:3.20\n"], quotes=YQ)
GLS = "deploy:\n  stage: deploy\n  id_tokens:\n    VAULT_ID_TOKEN:\n      aud: https://vault.‹domain›\n  secrets:\n    DATABASE_PASSWORD:\n"
add(S("`.gitlab-ci.yml`", GL,
      [("`variables.<VAR>` (전역/잡 레벨)", "variables:\n  ‹VAR›: ‹q›«secret»‹q›\n  DOCKER_DRIVER: overlay2\n\nbuild:\n  stage: build\n  variables:\n    DB_PASSWORD: ‹q›«pw»‹q›\n  script:\n    - make build\n"),
       ("`variables.DOCKER_AUTH_CONFIG`", "variables:\n  DOCKER_AUTH_CONFIG: '{\"auths\":{\"‹reg›\":{\"auth\":\"«b64up»\"}}}'\n"),
       ("`image` / `services[]`", "test:\n  image:\n    name: ‹reg›/‹app›-ci:latest\n    entrypoint: [\"\"]\n  services:\n    - name: postgres:16\n      alias: db\n      variables:\n        POSTGRES_PASSWORD: ‹q›«pw»‹q›\n  script:\n    - pytest\n"),
       ("`secrets.<NAME>.vault`", GLS + "      vault: «ref=%p/db/password@kv;production/db/password@ops»\n      token: $VAULT_ID_TOKEN\n  script:\n    - ./deploy.sh\n"),
       ("`secrets.<NAME>.gcp_secret_manager`", GLS + "      gcp_secret_manager:\n        name: «secretname»\n        version: 2\n      token: $GCP_ID_TOKEN\n"),
       ("`secrets.<NAME>.azure_key_vault`", GLS + "      azure_key_vault:\n        name: «secretname»\n        version: «id:keyid»\n"),
       ("`secrets.<NAME>.gitlab_secrets_manager`", GLS + "      gitlab_secrets_manager:\n        name: «secretname»\n"),
       ("`secrets.<NAME>.token`", GLS + "      vault: ‹env›/db/password@kv\n      token: «ref=$VAULT_ID_TOKEN;$GCP_ID_TOKEN;$AZURE_JWT»\n"),
       ("`secrets.<NAME>.file`", GLS + "      vault: ‹env›/db/password@kv\n      file: «set=false;true»\n"),
       ("`id_tokens.<NAME>.aud`", "deploy:\n  id_tokens:\n    ID_TOKEN_1:\n      aud: «url=https://vault.‹domain›;https://gitlab.‹domain›;sts.amazonaws.com»\n  script:\n    - ./auth.sh\n")]))

JF = F("groovy", ["Jenkinsfile", "ci/Jenkinsfile", "{app}/Jenkinsfile"], head=["pipeline {\n  agent any\n", "pipeline {\n  agent { label 'linux' }\n  options { timestamps() }\n"],
       tail="  stages {\n    stage('Build') {\n      steps {\n        sh 'make build'\n      }\n    }\n  }\n}\n")
JF2 = F("groovy", ["Jenkinsfile", "ci/deploy.Jenkinsfile"], head=["pipeline {\n  agent any\n", "pipeline {\n  agent { label 'deploy' }\n"], tail="}\n")
add(S("`Jenkinsfile`", JF,
      [("`environment.<VAR> = credentials('<id>')`", "  environment {\n    REGISTRY_CREDS = credentials('«secretname»')\n    ‹VAR› = credentials('«secretname»')\n  }\n"),
       ("`environment.<VAR> = '<literal>'`", "  environment {\n    ‹VAR› = '«secret¦apikey»'\n    DB_PASSWORD = \"«pw»\"\n  }\n"),
       ("`withCredentials([...])`", "  stages {\n    stage('Deploy') {\n      steps {\n        withCredentials([string(credentialsId: '«secretname»', variable: 'TOKEN'),\n"
                                   "                         sshUserPrivateKey(credentialsId: '«secretname»', keyFileVariable: 'KEYFILE', passphraseVariable: 'PASS', usernameVariable: 'SSH_USER')]) {\n"
                                   "          sh './deploy.sh'\n        }\n      }\n    }\n  }\n", [JF2]),
       ("참고: `usernamePassword(credentialsId", "  stages {\n    stage('Publish') {\n      steps {\n        withCredentials([usernamePassword(credentialsId: '«secretname»', usernameVariable: 'REG_USER', passwordVariable: 'REG_PASS'),\n"
                                              "                         file(credentialsId: '«secretname»', variable: 'KUBECONFIG')]) {\n          sh 'docker login -u \"$REG_USER\" --password-stdin <<< \"$REG_PASS\"'\n        }\n      }\n    }\n  }\n", [JF2])]))

JX = ("<?xml version='1.1' encoding='UTF-8'?>\n<com.cloudbees.plugins.credentials.SystemCredentialsProvider plugin=\"credentials@1337.v60b_d7b_c7b_c9f\">\n"
      "  <domainCredentialsMap class=\"hudson.util.CopyOnWriteMap$Hash\">\n    <entry>\n      <com.cloudbees.plugins.credentials.domains.Domain>\n"
      "        <specifications/>\n      </com.cloudbees.plugins.credentials.domains.Domain>\n      <java.util.concurrent.CopyOnWriteArrayList>\n")
JXT = "      </java.util.concurrent.CopyOnWriteArrayList>\n    </entry>\n  </domainCredentialsMap>\n</com.cloudbees.plugins.credentials.SystemCredentialsProvider>\n"
JE = "enc:jenkins"


def jc(cls, body):
    return (f"        <{cls}>\n          <scope>GLOBAL</scope>\n          <id>«secretname»</id>\n          <description>‹app› ‹env›</description>\n"
            + body + f"        </{cls}>\n")


add(S("Jenkins `credentials.xml`", F("xml", ["var/lib/jenkins/credentials.xml", "jenkins_home/credentials.xml"], head=JX, tail=JXT),
      [("`UsernamePasswordCredentialsImpl`", jc("com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl",
                                               f"          <username>«user»</username>\n          <password>«{JE}¦{JE}¦pw¦{JE}¦pw»</password>\n")),
       ("`StringCredentialsImpl`", jc("org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl", f"          <secret>«{JE}¦token¦{JE}¦{JE}¦ghp»</secret>\n")),
       ("`FileCredentialsImpl`", jc("org.jenkinsci.plugins.plaincredentials.impl.FileCredentialsImpl",
                                   f"          <fileName>«set=‹app›-‹env›.env;kubeconfig;service-account.json»</fileName>\n          <secretBytes>«{JE}»</secretBytes>\n")),
       ("`BasicSSHUserPrivateKey`", jc("com.cloudbees.jenkins.plugins.sshcredentials.impl.BasicSSHUserPrivateKey",
                                      f"          <username>«user»</username>\n          <passphrase>«{JE}¦pw»</passphrase>\n"
                                      "          <privateKeySource class=\"com.cloudbees.jenkins.plugins.sshcredentials.impl.BasicSSHUserPrivateKey$DirectEntryPrivateKeySource\">\n"
                                      f"            <privateKey>«{JE}¦pem:openssh¦{JE}¦pem:rsa¦{JE}»</privateKey>\n          </privateKeySource>\n")),
       ("`CertificateCredentialsImpl`", jc("com.cloudbees.plugins.credentials.impl.CertificateCredentialsImpl",
                                          f"          <password>«{JE}¦pw»</password>\n          <keyStoreSource class=\"com.cloudbees.plugins.credentials.impl.CertificateCredentialsImpl$UploadedKeyStoreSource\">\n"
                                          f"            <uploadedKeystoreBytes>«{JE}¦p12¦{JE}»</uploadedKeystoreBytes>\n          </keyStoreSource>\n")),
       ("`GitLabApiTokenImpl`(gitlab-plugin)", jc("com.dabsquared.gitlabjenkins.connection.GitLabApiTokenImpl", f"          <apiToken>«{JE}¦glpat»</apiToken>\n")),
       ("참고: 실제 XML에서는 Secret 값이", jc("com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl",
                                         f"          <username>‹user›</username>\n          <password>«{JE}¦pw¦{JE}¦pw¦{JE}»</password>\n"))]))

add(S("`.circleci/config.yml`", F("yaml", [".circleci/config.yml"], head=["version: 2.1\n", "version: 2.1\norbs:\n  node: circleci/node@5.2\n"], quotes=YQ),
      [("`jobs.<name>.environment.<VAR>`", ["jobs:\n  build:\n    docker:\n      - image: cimg/node:20.11\n    environment:\n      ‹VAR›: ‹q›«secret»‹q›\n    steps:\n      - checkout\n",
                                            "executors:\n  default:\n    docker:\n      - image: cimg/base:2024.02\n    environment:\n      ‹VAR›: ‹q›«secret»‹q›\n"]),
       ("`jobs.<name>.docker[].environment.<VAR>`", "jobs:\n  test:\n    docker:\n      - image: cimg/python:3.12\n        environment:\n          DATABASE_URL: postgresql://‹user›:«pw»@localhost/‹db›\n"
                                                   "      - image: cimg/postgres:16.1\n        environment:\n          POSTGRES_PASSWORD: ‹q›«pw»‹q›\n"),
       ("`jobs.<name>.docker[].auth.username`", "jobs:\n  build:\n    docker:\n      - image: ‹org›/‹app›-build:latest\n        auth:\n          username: «user»\n"
                                               "          password: «pw¦ref=$DOCKERHUB_PASSWORD¦dckr¦pw¦dckr»\n"),
       ("`jobs.<name>.docker[].aws_auth.aws_access_key_id`", "jobs:\n  build:\n    docker:\n      - image: ‹account›.dkr.ecr.‹region›.amazonaws.com/‹app›:latest\n        aws_auth:\n"
                                                            "          aws_access_key_id: «akid»\n          aws_secret_access_key: «awssk»\n"),
       ("`jobs.<name>.docker[].aws_auth.oidc_role_arn`", "jobs:\n  build:\n    docker:\n      - image: ‹account›.dkr.ecr.‹region›.amazonaws.com/‹app›:latest\n        aws_auth:\n          oidc_role_arn: «id:arn_role»\n"),
       ("`jobs.<name>.docker[].gcp_auth.oidc_service_account`", "jobs:\n  build:\n    docker:\n      - image: ‹region›-docker.pkg.dev/‹project›/‹app›/ci:latest\n        gcp_auth:\n"
                                                               "          oidc_service_account: «id:sa_email»\n          workload_identity_pool: «id=projects/‹account›/locations/global/workloadIdentityPools/circleci»\n"
                                                               "          workload_identity_provider: «id=projects/‹account›/locations/global/workloadIdentityPools/circleci/providers/‹org›»\n")]))

add(S("`.travis.yml`", F("yaml", [".travis.yml"], head=["language: python\npython:\n  - \"3.12\"\n", "language: node_js\nnode_js: 20\n"], quotes=YQ),
      [("`env.global[]` / `env[]` / `env.jobs[]`", ["env:\n  global:\n    - CAMPFIRE_TOKEN=«token»\n    - ‹VAR›=«secret»\n", "env:\n  jobs:\n    - DB_PASSWORD=«pw» TEST_SUITE=unit\n"]),
       ("`env.global[].secure`", "env:\n  global:\n    - secure: «enc:travis»\n    - LOG_LEVEL=info\n"),
       ("`notifications.<service>.rooms` (campfire)", "notifications:\n  campfire:\n    rooms:\n      - ‹org›:«token»@1234‹idx›\n    on_success: change\n"),
       ("`deploy.token` (alias `api_key`)", ["deploy:\n  provider: releases\n  token: «ghp»\n  file: dist/‹app›.tar.gz\n", "deploy:\n  provider: releases\n  api_key: «ghp»\n"]),
       ("`deploy.password`", "deploy:\n  provider: releases\n  username: ‹user›\n  password: ‹q›«pw»‹q›\n"),
       ("`deploy.username` (alias `user`)", ["deploy:\n  provider: releases\n  username: «user»\n", "deploy:\n  provider: releases\n  user: «user»\n"]),
       ("`deploy.access_key_id` / `deploy.secret_access_key`", "deploy:\n  - provider: s3\n    access_key_id: «akid»\n    secret_access_key: «awssk»\n    bucket: ‹app›-artifacts\n"
                                                               "  - provider: heroku\n    api_key: «herokukey»\n    app: ‹app›-‹env›\n")]))

BB = [F("yaml", ["bitbucket-pipelines.yml"], head=["image: atlassian/default-image:4\n", ""], quotes=YQ),
      F("yaml", ["bitbucket-pipelines.yml"], head=["# ‹app› pipelines\n"], quotes=YQ)]
add(S("`bitbucket-pipelines.yml`", BB,
      [("`image.username` / `image.password`", "definitions:\n  services:\n    redis:\n      image:\n        name: ‹reg›/redis:7\n        username: «user»\n        password: «pw¦ref=$DOCKER_HUB_PASSWORD»\n"),
       ("`image.aws.access-key`", "pipelines:\n  default:\n    - step:\n        image:\n          name: ‹account›.dkr.ecr.‹region›.amazonaws.com/‹app›:latest\n          aws:\n"
                                 "            access-key: «akid¦ref=$AWS_ACCESS_KEY»\n            secret-key: «awssk¦ref=$AWS_SECRET_KEY»\n        script:\n          - make test\n"),
       ("`image.aws.oidc-role`", "pipelines:\n  default:\n    - step:\n        oidc: true\n        image:\n          name: ‹account›.dkr.ecr.‹region›.amazonaws.com/‹app›:latest\n          aws:\n"
                                "            oidc-role: «id:arn_role»\n        script:\n          - make test\n"),
       ("`definitions.services.<name>.variables.<VAR>`", "definitions:\n  services:\n    postgres:\n      image: postgres:16\n      variables:\n        POSTGRES_PASSWORD: ‹q›«pw»‹q›\n        POSTGRES_DB: ‹db›\n"),
       ("최상위/step 레벨 `variables`는 스키마에 없음", "pipelines:\n  custom:\n    deploy:\n      - variables:\n          - name: «set=ENVIRONMENT;TARGET;REGION»\n            default: «set=‹env›;‹region›»\n"
                                                   "            allowed-values: [prod, staging, dev]\n      - step:\n          script:\n            - ./deploy.sh\n"),
       ("`definitions.services.<name>.image` / step `image`",
        ["options:\n  runtime:\n    self-hosted:\n      storage:\n        aws:\n          access-key: «akid»\n          secret-key: «awssk»\n",
         "options:\n  runtime:\n    self-hosted:\n      storage:\n        gcp:\n          key-file: «sajson|b64»\n"])]))

AZP = F("yaml", ["azure-pipelines.yml", ".azure/pipelines/{app}.yml"], head=["trigger:\n  - main\npool:\n  vmImage: ubuntu-latest\n", "trigger: none\n"], quotes=YQ)
AZT = ["steps:\n  - task: FtpUpload@2\n    inputs:\n      serverUrl: ftp://ftp.‹domain›\n      username: ‹user›\n      password: «pw»\n"
       "  - task: SqlAzureDacpacDeployment@1\n    inputs:\n      SqlUsername: ‹user›\n      SqlPassword: «pw»\n  - task: DecryptFile@1\n    inputs:\n      cipher: des3\n      inFile: secrets.enc\n      passphrase: «pw»\n",
       "steps:\n  - task: AzureRmWebAppDeployment@4\n    inputs:\n      PublishProfilePath: profile.xml\n      PublishProfilePassword: «pw»\n  - task: XamariniOS@1\n    inputs:\n      signingP12Password: «pw»\n"
       "  - task: ServiceFabricDeploy@1\n    inputs:\n      registryUserName: ‹user›\n      registryPassword: «pw»\n"]
add(S("`azure-pipelines.yml`", [AZP, F("yaml", ["pipelines/{app}-release.yml", "azure-pipelines.yml"], head=["pool:\n  name: ‹org›-agents\n"], quotes=YQ)],
      [("`variables.<VAR>` (mapping)", "variables:\n  ‹VAR›: ‹q›«secret»‹q›\n  buildConfiguration: Release\n"),
       ("`variables[].name` + `variables[].value`", "variables:\n  - name: dbPassword\n    value: ‹q›«pw»‹q›\n    readonly: true\n  - name: buildConfiguration\n    value: Release\n"),
       ("`variables[].group`", "variables:\n  - group: «secretname»\n  - name: region\n    value: ‹region›\n"),
       ("`steps[].env.<VAR>` (script/bash/powershell)", "steps:\n  - script: ./deploy.sh\n    env:\n      API_TOKEN: «ref=$(%s)¦token¦ref=$(%s)¦apikey¦ref=$(%s)»\n"),
       ("시크릿 변수는 UI/variable group/Key Vault", "steps:\n  - task: AzureKeyVault@2\n    inputs:\n      azureSubscription: ‹org›-sc\n      KeyVaultName: «secretname=kv-‹app›-‹env›»\n"
                                                 "      SecretsFilter: '«set=*;DbPassword,ApiKey»'\n"),
       ("task별 `inputs` 중 비밀 성격 key", AZT)]))

add(S("`buildspec.yml`", F("yaml", ["buildspec.yml", "ci/buildspec-{env}.yml"], head="version: 0.2\n",
                           tail="phases:\n  build:\n    commands:\n      - make build\n", quotes=YQ),
      [("`env.variables.<KEY>`", "env:\n  variables:\n    ‹VAR›: ‹q›«secret»‹q›\n    NODE_ENV: production\n"),
       ("`env.parameter-store.<KEY>`", "env:\n  parameter-store:\n    DB_PASSWORD: «ref=/‹env›/‹app›/db-password;/‹app›/‹env›/api_key»\n"),
       ("`env.secrets-manager.<KEY>`", "env:\n  secrets-manager:\n    DOCKERHUB_TOKEN: \"«ref=‹env›/dockerhub:token;arn:aws:secretsmanager:‹region›:‹account›:secret:‹app›-db:password::»\"\n"),
       ("`env.git-credential-helper`", "env:\n  git-credential-helper: «set=yes;no»\n")]))

add(S("`cloudbuild.yaml`", F("yaml", ["cloudbuild.yaml", "build/cloudbuild-{env}.yaml"], head=["", "timeout: 1200s\n"]),
      [("`steps[].env[]` / `options.env[]`", ["steps:\n- name: gcr.io/cloud-builders/docker\n  env:\n  - 'DB_PASSWORD=«pw»'\n  - '‹VAR›=«secret»'\n  args: ['build', '-t', 'gcr.io/‹project›/‹app›', '.']\n",
                                              "options:\n  env:\n  - 'DB_PASSWORD=«pw»'\n  - '‹VAR›=«secret»'\nsteps:\n- name: gcr.io/cloud-builders/gcloud\n  args: ['app', 'deploy']\n"]),
       ("`steps[].secretEnv[]` / `options.secretEnv`", "steps:\n- name: gcr.io/cloud-builders/npm\n  entrypoint: bash\n  args: ['-c', 'npm publish']\n  secretEnv: ['«envname=NPM_TOKEN;DEPLOY_KEY»']\n"),
       ("`availableSecrets.secretManager[].versionName`", "availableSecrets:\n  secretManager:\n  - versionName: «ref=projects/‹project›/secrets/%n/versions/latest»\n    env: «envname»\n"),
       ("`availableSecrets.inline[].kmsKeyName`", "availableSecrets:\n  inline:\n  - kmsKeyName: «ref=projects/‹project›/locations/global/keyRings/‹app›/cryptoKeys/build»\n    envMap:\n      NPM_TOKEN: «enc:kms»\n"),
       ("`secrets[].kmsKeyName` / `.secretEnv`", "secrets:\n- kmsKeyName: projects/‹project›/locations/global/keyRings/‹app›/cryptoKeys/legacy\n  secretEnv:\n    DOCKER_PASSWORD: «enc:kms»\n"),
       ("`substitutions.<_VAR>`", "substitutions:\n  _REGION: ‹region›\n  _API_TOKEN: «token»\n")]))

DR = "kind: pipeline\ntype: docker\nname: default\n\n"
add(S("`.drone.yml`", F("yaml", [".drone.yml"], head=[DR, "---\n" + DR], quotes=YQ),
      [("`steps[].environment.<VAR>`: 평문", "steps:\n- name: test\n  image: golang:1.22\n  environment:\n    DB_PASSWORD: ‹q›«pw»‹q›\n    ‹VAR›:\n      from_secret: «secretname»\n  commands:\n  - go test ./...\n"),
       ("`steps[].environment.<VAR>.from_secret`", "steps:\n- name: release\n  image: alpine\n  environment:\n    GITHUB_TOKEN:\n      from_secret: «secretname=github_token;gh_pat;release_token»\n"),
       ("`image_pull_secrets[]`", "steps:\n- name: build\n  image: ‹reg›/‹app›-builder:1\nimage_pull_secrets:\n- «secretname=dockerconfigjson;dockerconfig;‹app›_registry»\n"),
       ("`kind: secret` 문서의 `data`", "steps:\n- name: deploy\n  image: alpine\n\n---\nkind: secret\nname: «secretname»\ndata: «enc:drone»\n"),
       ("`steps[].settings.<key>`", "steps:\n- name: publish\n  image: plugins/docker\n  settings:\n    repo: ‹reg›/‹app›\n    username: ‹user›\n    password: ‹q›«pw¦dckr»‹q›\n    api_key:\n      from_secret: «secretname»\n"),
       ("`kind: secret`의 `get.path`", "steps:\n- name: deploy\n  image: alpine\n\n---\nkind: secret\nname: ‹app›_token\nget:\n  path: «ref=%p»\n  name: «secretname=token;password;api_key»\n")]))

# ==== 클라우드 CLI 자격증명 =========================================================================================

INIQ = ("",)
AWSC = F("ini", ["home/{user}/.aws/credentials", "root/.aws/credentials", "home/{user}/.aws/credentials"], head=["", "# managed by ‹app›-bootstrap\n"])
add(S("`~/.aws/credentials`", AWSC,
      [("`aws_access_key_id`", "[‹app›-‹env›]\naws_access_key_id = «akid»\naws_secret_access_key = «awssk»\n"),
       ("`aws_secret_access_key`", "[default]\naws_secret_access_key = «awssk»\naws_access_key_id = «akid»\n"),
       ("`aws_session_token`", "[‹app›-session]\naws_access_key_id = «akid»\naws_secret_access_key = «awssk»\naws_session_token = «awsst»\n"),
       ("참고: 위 3개만", "[default]\naws_access_key_id = «akid»\naws_secret_access_key = «awssk»\n\n[‹app›-‹env›]\naws_access_key_id = «akid»\naws_secret_access_key = «awssk»\naws_session_token = «awsst»\n")]))

add(S("`~/.aws/config`", F("ini", ["home/{user}/.aws/config", "root/.aws/config"], head=["[default]\nregion = ‹region›\noutput = json\n\n", ""]),
      [("`aws_access_key_id` / `aws_secret_access_key` / `aws_session_token`", "[profile ‹app›]\nregion = ‹region›\naws_access_key_id = «akid»\naws_secret_access_key = «awssk»\naws_session_token = «awsst»\n"),
       ("`credential_process`", ["[profile ‹app›-ci]\ncredential_process = «cmd=/usr/local/bin/aws-vault export --format=json ‹app›»\n",
                                 "[profile ‹app›-ci]\ncredential_process = /opt/‹app›/bin/get-creds --client-secret «secret» --format json\n",
                                 "[profile ‹app›-okta]\ncredential_process = «cmd=okta-aws-cli --profile ‹env› --format credential-process»\n"]),
       ("`sso_session`, `sso_account_id`", "[profile ‹app›-sso]\nsso_session = «set=‹org›»\nsso_account_id = «id:account»\nsso_role_name = «set=AdministratorAccess;ReadOnly;PowerUserAccess»\nregion = ‹region›\n\n"
                                         "[sso-session ‹org›]\nsso_start_url = «url=https://‹org›.awsapps.com/start»\nsso_region = «set=‹region›»\nsso_registration_scopes = «set=sso:account:access»\n"),
       ("`web_identity_token_file`", "[profile ‹app›-irsa]\nrole_arn = arn:aws:iam::‹account›:role/‹app›\nweb_identity_token_file = «path:token»\n"),
       ("`role_arn`, `source_profile`", "[profile ‹app›-admin]\nrole_arn = «id:arn_role»\nsource_profile = «set=default;‹org›»\nexternal_id = «id=‹org›-‹app›-ext;‹app›-‹env›-7731»\n"
                                       "mfa_serial = «id=arn:aws:iam::‹account›:mfa/‹user›»\ncredential_source = «set=Ec2InstanceMetadata;Environment;EcsContainer»\n")]))


def sa_json(target):
    """A service account key file; the target field and the private key are labeled."""
    fields = [("type", "set=service_account"), ("project_id", "id:project"), ("private_key_id", "id:keyid"),
              ("private_key", "pem:pkcs8|json"), ("client_email", "id:sa_email"), ("client_id", "id:numeric"),
              ("auth_uri", "url=https://accounts.google.com/o/oauth2/auth"), ("token_uri", "url=https://oauth2.googleapis.com/token"),
              ("auth_provider_x509_cert_url", "url=https://www.googleapis.com/oauth2/v1/certs"),
              ("client_x509_cert_url", "url=https://www.googleapis.com/robot/v1/metadata/x509/‹app›%40‹project›.iam.gserviceaccount.com"),
              ("universe_domain", "set=googleapis.com")]
    plain = {"type": "service_account", "project_id": "‹project›", "client_email": "‹app›@‹project›.iam.gserviceaccount.com",
             "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token",
             "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs", "universe_domain": "googleapis.com"}
    rows = []
    for name, spec in fields:
        if name in target or name == "private_key":
            value = f"«{spec}»" + ("\\n" if name == "private_key" else "")
        elif name in plain:
            value = plain[name]
        else:
            value = f"«{spec}»"
        rows.append(f'  "{name}": "{value}"')
    return "{\n" + ",\n".join(rows) + "\n}\n"


add(S("GCP 서비스 계정 키 JSON", F("json", ["secrets/{project}-sa.json", "home/{user}/keys/{app}-sa.json", "deploy/{env}/gcp-key.json"]),
      [("`type`: 고정값", sa_json({"type"})), ("`project_id`", sa_json({"project_id"})), ("`private_key_id`", sa_json({"private_key_id"})),
       ("`private_key`: RSA 개인키", sa_json(set())), ("`client_email`", sa_json({"client_email"})), ("`client_id`: 숫자 ID", sa_json({"client_id"})),
       ("`auth_uri`, `token_uri`", sa_json({"auth_uri", "token_uri", "auth_provider_x509_cert_url", "client_x509_cert_url"})),
       ("`universe_domain`", sa_json({"universe_domain"}))]))


def au(**labels):
    """An authorized_user ADC file: client_secret and refresh_token always labeled, other fields when asked."""
    f = {"account": labels.get("account", ""), "client_id": labels.get("client_id", "‹account›-‹app›desktop.apps.googleusercontent.com"),
         "client_secret": "«gocspx»", "quota_project_id": labels.get("quota_project_id", "‹project›"), "refresh_token": "«grefresh»",
         "type": labels.get("type", "authorized_user"), "universe_domain": labels.get("universe_domain", "googleapis.com")}
    f.update({k: v for k, v in labels.items() if k not in f})
    return "{\n" + ",\n".join(f'  "{k}": "{v}"' for k, v in f.items()) + "\n}\n"


EXT = ('{\n  "type": "external_account",\n  "audience": "//iam.googleapis.com/projects/‹account›/locations/global/workloadIdentityPools/‹org›/providers/aws",\n'
       '  "subject_token_type": "urn:ietf:params:aws:token-type:aws4_request",\n  "token_url": "https://sts.googleapis.com/v1/token",\n')
ADC = F("json", ["home/{user}/.config/gcloud/application_default_credentials.json", "root/.config/gcloud/application_default_credentials.json"])
add(S("`application_default_credentials.json`", ADC,
      [("(authorized_user) `type`", au(type="«set=authorized_user»")),
       ("(authorized_user) `client_id`", au(client_id="«id:gclient»")),
       ("(authorized_user) `client_secret`", au()),
       ("(authorized_user) `refresh_token`", au(account="‹email›")),
       ("(authorized_user) `quota_project_id`", au(quota_project_id="«id:project»")),
       ("(authorized_user) `account`(선택", au(account="«id:email»", universe_domain="«set=googleapis.com»", rapt_token="«token»", token="«ya29»",
                                             expiry="«set=2026-11-26T09:12:44Z;2026-12-01T00:00:00.000Z»")),
       ("(external_account) `type`=`external_account`", '{\n  "type": "«set=external_account»",\n  "audience": "«id=//iam.googleapis.com/projects/‹account›/locations/global/workloadIdentityPools/‹org›/providers/aws»",\n'
                                                       '  "subject_token_type": "«set=urn:ietf:params:aws:token-type:aws4_request;urn:ietf:params:oauth:token-type:jwt»",\n  "token_url": "«url=https://sts.googleapis.com/v1/token»",\n'
                                                       '  "service_account_impersonation_url": "«url=https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/‹app›@‹project›.iam.gserviceaccount.com:generateAccessToken»",\n'
                                                       '  "service_account_impersonation": {\n    "token_lifetime_seconds": «set=3600;1800»\n  },\n  "credential_source": {\n    "file": "/var/run/secrets/tokens/gcp-ksa/token"\n  }\n}\n'),
       ("(external_account) `credential_source.file`", EXT + '  "credential_source": {\n    "file": "«path:token»",\n    "format": {\n      "type": "text"\n    }\n  }\n}\n'),
       ("(external_account) `credential_source.url`", EXT + '  "credential_source": {\n    "url": "«url=http://169.254.169.254/metadata/identity/oauth2/token?api-version=2018-02-01&resource=api://‹app›;http://‹app›-sts.internal/token»",\n'
                                                            '    "headers": {\n      "Metadata": "True",\n      "Authorization": "Bearer «jwt»"\n    },\n'
                                                            '    "format": {\n      "type": "«set=json»",\n      "subject_token_field_name": "«set=access_token;id_token»"\n    }\n  }\n}\n'),
       ("(external_account) `credential_source.executable.command`", EXT + '  "credential_source": {\n    "executable": {\n      "command": "«cmd=/usr/local/bin/‹app›-oidc --audience=gcp»",\n'
                                                                          '      "timeout_millis": «set=5000;30000»,\n      "output_file": "«path=/tmp/‹app›-token.json;/var/cache/‹app›/oidc.json»"\n    }\n  }\n}\n'),
       ("(external_account) `credential_source.environment_id`", EXT + '  "credential_source": {\n    "environment_id": "«set=aws1»",\n    "region_url": "«url=http://169.254.169.254/latest/meta-data/placement/availability-zone»",\n'
                                                                      '    "url": "http://169.254.169.254/latest/meta-data/iam/security-credentials",\n'
                                                                      '    "regional_cred_verification_url": "«url=https://sts.{region}.amazonaws.com?Action=GetCallerIdentity&Version=2011-06-15»",\n'
                                                                      '    "imdsv2_session_token_url": "«url=http://169.254.169.254/latest/api/token»"\n  }\n}\n'),
       ("(external_account) `client_id`, `client_secret`", EXT + '  "client_id": "«id:gclient»",\n  "client_secret": "«gocspx»",\n  "workforce_pool_user_project": "«id:project»",\n'
                                                                '  "credential_source": {\n    "file": "/var/run/secrets/tokens/gcp-ksa/token"\n  }\n}\n'),
       ("`external_account_authorized_user`", '{\n  "type": "external_account_authorized_user",\n  "audience": "//iam.googleapis.com/locations/global/workforcePools/‹org›/providers/oidc",\n'
                                              '  "refresh_token": "«token»",\n  "token_url": "https://sts.googleapis.com/v1/oauthtoken",\n  "token_info_url": "https://sts.googleapis.com/v1/introspect",\n'
                                              '  "client_id": "«id=‹app›-workforce;‹org›-cli»",\n  "client_secret": "«secret»",\n  "token": "«ya29»",\n  "revoke_url": "https://sts.googleapis.com/v1/oauthtoken/revoke",\n'
                                              '  "quota_project_id": "‹project›"\n}\n'),
       ("`impersonated_service_account`", '{\n  "type": "impersonated_service_account",\n  "service_account_impersonation_url": "«url=https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/‹app›@‹project›.iam.gserviceaccount.com:generateAccessToken»",\n'
                                          '  "delegates": [],\n  "source_credentials": {\n    "type": "authorized_user",\n    "client_id": "‹account›-cli.apps.googleusercontent.com",\n'
                                          '    "client_secret": "«gocspx»",\n    "refresh_token": "«grefresh»"\n  }\n}\n'),
       ("`service_account`: 서비스 계정 키 JSON과 동일", sa_json({"type"})),
       ("`gdch_service_account`", '{\n  "type": "«set=gdch_service_account»",\n  "format_version": "1",\n  "project": "‹project›",\n  "private_key_id": "«id:keyid»",\n'
                                  '  "private_key": "«pem:ec|json»\\n",\n  "name": "‹app›-sa",\n  "ca_cert_path": "«path:cert»",\n  "token_uri": "https://service-identity.‹domain›/authenticate"\n}\n')]))

MSAL_CLIENT = "04b07795-8ddb-461a-bbee-02f9e1bf7b46"  # the Azure CLI's public client id
MSAL = ('{\n  "AccessToken": {\n    "‹account›.‹app›-login.microsoftonline.com-accesstoken-' + MSAL_CLIENT + '-organizations-https://management.core.windows.net//.default": {\n'
        '      "credential_type": "AccessToken",\n      "secret": "«jwt»",\n      "home_account_id": "‹account›.‹app›",\n      "environment": "login.microsoftonline.com",\n'
        '      "client_id": "' + MSAL_CLIENT + '",\n      "target": "https://management.core.windows.net//.default",\n      "realm": "organizations",\n      "expires_on": "1764149000"\n    }\n  },\n'
        '  "RefreshToken": {\n    "‹account›.‹app›-login.microsoftonline.com-refreshtoken-' + MSAL_CLIENT + '--https://management.core.windows.net//.default": {\n'
        '      "credential_type": "RefreshToken",\n      "secret": "«msrt»",\n      "home_account_id": "‹account›.‹app›",\n      "environment": "login.microsoftonline.com",\n'
        '      "client_id": "' + MSAL_CLIENT + '"\n    }\n  },\n  "Account": {\n    "‹account›.‹app›-login.microsoftonline.com-organizations": {\n'
        '      "home_account_id": "‹account›.‹app›",\n      "environment": "login.microsoftonline.com",\n      "username": "«id:email»",\n      "authority_type": "MSSTS"\n    }\n  },\n'
        '  "AppMetadata": {\n    "appmetadata-login.microsoftonline.com-' + MSAL_CLIENT + '": {\n      "client_id": "' + MSAL_CLIENT + '",\n      "environment": "login.microsoftonline.com"\n    }\n  }\n}\n')
HTTP_CACHE = ("(dp0\n(Vget\np1\nVhttps://login.microsoftonline.com/common/discovery/instance\np2\ntp3\n(dp4\nVtenant_discovery_endpoint\np5\n"
              "V«url=https://login.microsoftonline.com/organizations/v2.0/.well-known/openid-configuration;https://login.microsoftonline.com/common/v2.0/.well-known/openid-configuration»\np6\n"
              "sVapi-version\np7\nV1.1\np8\nss.")  # a protocol-0 pickle (ASCII) of the discovery response cache
AZ_DIR = "home/{user}/.azure/"
add(S("`~/.azure/`", F("json", [AZ_DIR + "msal_token_cache.json"]),
      [("`msal_token_cache.json`", MSAL),
       ("`service_principal_entries.json`", ['[\n  {\n    "client_id": "«id:uuid»",\n    "tenant": "«id:uuid»",\n    "client_secret": "«azsecret»"\n  }\n]\n',
                                             '[\n  {\n    "client_id": "«id:uuid»",\n    "tenant": "«id:uuid»",\n    "certificate": "«path:cert»",\n    "use_cert_sn_issuer": true\n  }\n]\n',
                                             '[\n  {\n    "client_id": "«id:uuid»",\n    "tenant": "«id:uuid»",\n    "client_assertion": "«jwt»"\n  }\n]\n'],
        [F("json", [AZ_DIR + "service_principal_entries.json"])]),
       ("`azureProfile.json`", '{\n  "installationId": "«id:uuid»",\n  "subscriptions": [\n    {\n      "id": "«id:uuid»",\n      "name": "‹org›-‹env›",\n      "state": "Enabled",\n'
                               '      "user": {\n        "name": "«id:email»",\n        "type": "user"\n      },\n      "isDefault": true,\n      "tenantId": "«id:uuid»",\n'
                               '      "environmentName": "AzureCloud"\n    }\n  ]\n}\n', [F("json", [AZ_DIR + "azureProfile.json"])]),
       ("`accessTokens.json` (CLI 2.30 미만", ['[\n  {\n    "tokenType": "Bearer",\n    "expiresIn": 3599,\n    "expiresOn": "2026-11-26 18:04:11.000000",\n'
                                               '    "resource": "https://management.core.windows.net/",\n    "accessToken": "«jwt»",\n    "refreshToken": "«msrt»",\n'
                                               '    "identityProvider": "live.com",\n    "userId": "‹email›",\n    "isMRRT": true,\n    "_clientId": "' + MSAL_CLIENT + '",\n'
                                               '    "_authority": "https://login.microsoftonline.com/common"\n  }\n]\n',
                                               '[\n  {\n    "servicePrincipalId": "«id:uuid»",\n    "servicePrincipalTenant": "«id:uuid»",\n    "accessToken": "«azsecret»"\n  }\n]\n',
                                               '[\n  {\n    "servicePrincipalId": "«id:uuid»",\n    "servicePrincipalTenant": "«id:uuid»",\n    "certificateFile": "«path:cert»",\n'
                                               '    "thumbprint": "«id:keyid|upper»",\n    "useCertSNIssuerAuth": false\n  }\n]\n'],
        [F("json", [AZ_DIR + "accessTokens.json"])]),
       ("`msal_http_cache.bin`", HTTP_CACHE, [F("pickle", [AZ_DIR + "msal_http_cache.bin"])]),
       ("`config` (INI)", ["[cloud]\nname = AzureCloud\n\n[storage]\naccount = «set=‹app›‹env›sa»\nkey = «azkey»\nauth_mode = «set=key»\n",
                           "[core]\noutput = table\n\n[storage]\naccount = ‹app›‹env›sa\nsas_token = «sas»\n",
                           "[storage]\nconnection_string = DefaultEndpointsProtocol=https;AccountName=‹app›‹env›sa;AccountKey=«azkey»;EndpointSuffix=core.windows.net\n"
                           "account_url = «url=https://‹app›‹env›sa.blob.core.windows.net»\n"],
        [F("ini", [AZ_DIR + "config"])])]))

OCI_BASE = [("user", "«id:ocid_user»"), ("fingerprint", "«id:fingerprint»"), ("key_file", "«path=~/.oci/oci_api_key.pem;/home/‹user›/.oci/‹app›.pem»"),
            ("tenancy", "«id:ocid_tenancy»"), ("region", "«set=ap-seoul-1;us-ashburn-1;eu-frankfurt-1;ap-tokyo-1»")]


def oci(extra=()):
    return "[DEFAULT]\n" + "".join(f"{k}={v}\n" for k, v in OCI_BASE + list(extra))


add(S("`~/.oci/config`", F("ini", ["home/{user}/.oci/config", "root/.oci/config"]),
      [("`user`: 사용자 OCID", oci()), ("`fingerprint`", oci()), ("`key_file`", oci()), ("`pass_phrase`", oci([("pass_phrase", "«pw»")])),
       ("`tenancy`", oci()), ("`region`", oci()), ("`security_token_file`", oci([("security_token_file", "«path=~/.oci/sessions/‹app›/token;/home/‹user›/.oci/sessions/DEFAULT/token»")]))]))

S3H = ("[default]\nhost_base = s3.amazonaws.com\nhost_bucket = %(bucket)s.s3.amazonaws.com\nuse_https = True\n", "[default]\nbucket_location = ‹region›\n")
add(S("`~/.s3cfg`", F("ini", ["home/{user}/.s3cfg", "root/.s3cfg"], head=S3H),
      [("`access_key`: AWS/S3", "access_key = «akid»\nsecret_key = «awssk»\n"),
       ("`secret_key`: 시크릿 키", "secret_key = «awssk»\naccess_key = «akid»\n"),
       ("`access_token`: 세션 토큰", "access_key = «akid»\nsecret_key = «awssk»\naccess_token = «awsst»\n"),
       ("`gpg_passphrase`", "encrypt = True\ngpg_command = /usr/bin/gpg\ngpg_passphrase = «pw»\n"),
       ("참고: 값이 `$VAR`로 시작하면", "access_key = «ref=$AWS_ACCESS_KEY_ID;$S3_ACCESS_KEY»\nsecret_key = «ref=$AWS_SECRET_ACCESS_KEY;$S3_SECRET_KEY»\n")]))

BOTO = F("ini", ["home/{user}/.boto", "etc/boto.cfg"], head=["", "# gsutil / boto config\n"])
add(S("`~/.boto`", BOTO,
      [("`Credentials.aws_access_key_id`", "[Credentials]\naws_access_key_id = «akid»\naws_secret_access_key = «awssk»\n"),
       ("`Credentials.aws_secret_access_key`", "[Credentials]\naws_secret_access_key = «awssk»\naws_access_key_id = «akid»\n"),
       ("`Credentials.aws_security_token`", "[Credentials]\naws_access_key_id = «akid»\naws_secret_access_key = «awssk»\naws_security_token = «awsst»\n"),
       ("`Credentials.gs_access_key_id`", "[Credentials]\ngs_access_key_id = «gshmacid»\ngs_secret_access_key = «gshmacsecret»\n"),
       ("`Credentials.gs_secret_access_key`", "[Credentials]\ngs_secret_access_key = «gshmacsecret»\ngs_access_key_id = «gshmacid»\n"),
       ("`Credentials.gs_oauth2_refresh_token`", "[Credentials]\ngs_oauth2_refresh_token = «grefresh»\n\n[GSUtil]\ndefault_project_id = ‹project›\n"),
       ("`Credentials.gs_service_key_file`", "[Credentials]\ngs_service_key_file = «path:json»\ngs_service_client_id = «id:sa_email»\n"),
       ("`Credentials.gs_service_key_file_password`", "[Credentials]\ngs_service_key_file = /etc/‹app›/key.p12\ngs_service_key_file_password = «pw»\n"),
       ("`Credentials.gs_external_account_file`", "[Credentials]\ngs_external_account_file = «path:json»\ngs_external_account_authorized_user_file = «path:json»\n"),
       ("`Boto.proxy_pass`", "[Boto]\nproxy = proxy.‹domain›\nproxy_port = 3128\nproxy_user = ‹user›\nproxy_pass = «pw»\n"),
       ("`OAuth2.client_secret`", "[OAuth2]\nclient_id = «id:gclient»\nclient_secret = «gocspx»\n")]))

DRIVE_TOKEN = '{"access_token":"«ya29»","token_type":"Bearer","refresh_token":"«grefresh»","expiry":"2026-11-26T10:00:00.000000+09:00"}'
add(S("`rclone.conf`", F("ini", ["home/{user}/.config/rclone/rclone.conf", "root/.config/rclone/rclone.conf"]),
      [("공통: `pass` 류 비밀번호", "[‹app›-sftp]\ntype = sftp\nhost = ‹fqdn›\nuser = ‹user›\npass = «obscured»\n\n[gdrive]\ntype = drive\nscope = drive\ntoken = " + DRIVE_TOKEN + "\n"),
       ("(s3) `access_key_id`", ["[‹app›-s3]\ntype = s3\nprovider = AWS\naccess_key_id = «akid»\nsecret_access_key = «awssk»\nsession_token = «awsst»\nregion = ‹region›\n",
                                 "[‹app›-s3]\ntype = s3\nprovider = AWS\nenv_auth = true\nsse_customer_algorithm = AES256\nsse_customer_key = «rnd:alnum=32»\n"
                                 "sse_customer_key_base64 = «b64key32»\nsse_customer_key_md5 = «hash:md5b64»\n"]),
       ("(sftp) `pass` (obscure)", ["[‹host›]\ntype = sftp\nhost = ‹fqdn›\nuser = ‹user›\npass = «obscured»\nkey_pem = «pem:openssh|esc»\n",
                                    "[‹host›]\ntype = sftp\nhost = ‹fqdn›\nuser = ‹user›\nkey_file = «path:ssh»\nkey_file_pass = «obscured»\n"]),
       ("(drive) `client_secret`", ["[gdrive]\ntype = drive\nclient_id = «id:gclient»\nclient_secret = «gocspx»\ntoken = " + DRIVE_TOKEN + "\n",
                                    "[gdrive-sa]\ntype = drive\nservice_account_file = «path:json»\n",
                                    "[gdrive-sa]\ntype = drive\nservice_account_credentials = {\"type\":\"service_account\",\"project_id\":\"‹project›\",\"private_key\":\"«pem:pkcs8|esc»\\n\",\"client_email\":\"‹app›@‹project›.iam.gserviceaccount.com\"}\n"]),
       ("(webdav) `pass` (obscure)", ["[‹app›-dav]\ntype = webdav\nurl = https://dav.‹domain›/remote.php/webdav\nvendor = nextcloud\nuser = ‹user›\npass = «obscured»\n",
                                      "[‹app›-dav]\ntype = webdav\nurl = https://dav.‹domain›/\nvendor = other\nbearer_token = «token»\n",
                                      "[‹app›-dav]\ntype = webdav\nurl = https://dav.‹domain›/\nbearer_token_command = «cmd=oidc-token ‹app›»\n"])]))

NETRC = F("netrc", ["home/{user}/.netrc", "root/.netrc", "home/{user}/_netrc"])
add(S("`~/.netrc`", NETRC,
      [("`machine`: 호스트 이름", "machine «set=‹fqdn›;api.heroku.com;gitlab.‹domain›;ftp.‹domain›;‹host›» login ‹user› password «pw»\ndefault login anonymous password ‹email›\n"),
       ("`login`: 사용자명", "machine ‹fqdn›\n  login «user»\n  password «pw»\n"),
       ("`password`: 비밀번호/토큰", ["machine api.github.com login ‹user› password «ghp»\n", "machine ‹fqdn›\n  login ‹user›\n  password \"«pw»\"\n"]),
       ("`account`: ftp 표준 보조", "machine ftp.‹domain›\n  login ‹user›\n  password «pw»\n  account «pw»\n"),
       ("`macdef`: 매크로 정의", "machine ftp.‹domain› login ‹user› password «pw»\nmacdef «set=init;upload;sync»\ncd /pub/‹app›\nbinary\n\n")]))

GITC = F("git-credentials", ["home/{user}/.git-credentials", "root/.git-credentials"])
add(S("`~/.git-credentials`", GITC,
      [("형식: 한 줄에 URL 하나", "https://‹user›:«pw»@git.‹domain›\nhttps://x-access-token:«ghp»@github.com\n"),
       ("`user`: 사용자명 / `pass`", "https://«user»:«glpat»@gitlab.‹domain›\n"),
       ("파일 위치: `~/.git-credentials`", "https://oauth2:«glpat»@gitlab.com\n",
        [F("git-credentials", ["home/{user}/.config/git/credentials", "home/{user}/.git-credentials", "home/{user}/.config/git/credentials"])])]))

VT = F("raw", ["home/{user}/.vault-token", "root/.vault-token"])
add(S("`~/.vault-token`", VT,
      [("내용: Vault CLI 기본", "«hvs»"), ("접두사 (Vault 1.10+)", "«vtnew»"), ("구버전 접두사", "«vtold»"), ("예시 형태", "«vtnew»")]))

# ==== 패키지 레지스트리 / 모니터링 ===================================================================================

NPM = F("npmrc", ["home/{user}/.npmrc", "{app}/.npmrc"], head=["registry=https://registry.npmjs.org/\n", "@‹org›:registry=https://npm.‹domain›/\n"])
add(S("`~/.npmrc`", NPM,
      [("`//<registry-host>/[path/]:_authToken`", ["//registry.npmjs.org/:_authToken=«npm»\n", "//npm.‹domain›/api/npm/:_authToken=«token»\n"]),
       ("`//<registry-host>/:_auth`", "//npm.‹domain›/:_auth=«b64up»\nalways-auth=true\n"),
       ("`//<registry-host>/:_password`", "//npm.‹domain›/:username=‹user›\n//npm.‹domain›/:_password=«pw|b64»\n"),
       ("`//<registry-host>/:username`", "//npm.‹domain›/:username=«user»\n//npm.‹domain›/:email=‹email›\n"),
       ("`//<registry-host>/:keyfile`", "//npm.‹domain›/:certfile=/etc/ssl/‹app›.crt\n//npm.‹domain›/:keyfile=«path:key»\n"),
       ("`//<registry-host>/:certfile`", "//npm.‹domain›/:certfile=«path:cert»\n"),
       ("참고: `_auth/_authToken", "//npm.‹domain›/:email=«id:email»\ncafile=«path:cert»\nstrict-ssl=true\n")]))

add(S("`.yarnrc.yml`", F("yaml", ["{app}/.yarnrc.yml", "home/{user}/.yarnrc.yml"], head=["nodeLinker: node-modules\n", "yarnPath: .yarn/releases/yarn-4.1.0.cjs\n"], quotes=YQ),
      [("`npmAuthToken`", "npmRegistryServer: \"https://registry.npmjs.org\"\nnpmAuthToken: ‹q›«npm»‹q›\n"),
       ("`npmAuthIdent`", "npmAlwaysAuth: true\nnpmAuthIdent: ‹q›‹user›:«pw»‹q›\n"),
       ("`npmRegistries.<registry-url>.npmAuthToken`", "npmRegistries:\n  \"https://npm.‹domain›\":\n    npmAlwaysAuth: true\n    npmAuthToken: ‹q›«token»‹q›\n"),
       ("`npmRegistries.<registry-url>.npmAuthIdent`", "npmRegistries:\n  \"https://npm.‹domain›\":\n    npmAuthIdent: ‹q›‹user›:«pw»‹q›\n"),
       ("`npmScopes.<scope>.npmAuthToken`", "npmScopes:\n  ‹org›:\n    npmRegistryServer: \"https://npm.pkg.github.com\"\n    npmAuthToken: ‹q›«ghp»‹q›\n"),
       ("`npmScopes.<scope>.npmAuthIdent`", "npmScopes:\n  ‹org›:\n    npmRegistryServer: \"https://npm.‹domain›\"\n    npmAuthIdent: ‹q›‹user›:«pw»‹q›\n"),
       ("`httpProxy` / `httpsProxy`", "httpProxy: \"http://‹user›:«pw»@proxy.‹domain›:3128\"\nhttpsProxy: \"«url=http://proxy.‹domain›:3128;http://10.0.0.1:8080»\"\n"),
       ("`httpsKeyFilePath`", "httpsCertFilePath: /etc/‹app›/client.crt\nhttpsKeyFilePath: «path:key»\n")]))

PYPI = F("ini", ["home/{user}/.pypirc", "root/.pypirc"], head=["[distutils]\nindex-servers =\n    pypi\n    ‹org›\n\n", ""])
add(S("`~/.pypirc`", PYPI,
      [("`[<index-name>] password`", ["[pypi]\nusername = __token__\npassword = «pypi»\n", "[‹org›]\nrepository = https://pypi.‹domain›/simple/\nusername = ‹user›\npassword = «pw»\n"]),
       ("`[<index-name>] username`", ["[pypi]\nusername = «user=__token__»\n", "[‹org›]\nrepository = https://pypi.‹domain›/\nusername = «user»\n"]),
       ("`[<index-name>] repository`", "[‹org›]\nrepository = «url=https://pypi.‹domain›/simple/;https://upload.pypi.org/legacy/;https://test.pypi.org/legacy/»\n")]))

add(S("`pip.conf`", F("ini", ["home/{user}/.config/pip/pip.conf", "etc/pip.conf", "{app}/venv/pip.conf"], head=["[global]\ntimeout = 60\n", "[global]\n"]),
      [("`global.index-url`", ["index-url = https://‹user›:«pw»@pypi.‹domain›/simple\n", "index-url = https://«token»@pkgs.dev.azure.com/‹org›/_packaging/‹app›/pypi/simple/\n"]),
       ("`global.extra-index-url`", ["extra-index-url = https://‹user›:«pw»@pypi.‹domain›/simple\n", "extra-index-url = https://__token__:«glpat»@gitlab.‹domain›/api/v4/projects/42/packages/pypi/simple\n"]),
       ("`global.client-cert`", "client-cert = «path:cert»\n"),
       ("`global.cert`", "cert = «path=/etc/ssl/certs/ca-certificates.crt;/etc/pki/tls/certs/‹org›-ca.pem»\n"),
       ("`global.proxy`", "proxy = http://‹user›:«pw»@proxy.‹domain›:3128\n")]))

M2 = F("xml", ["home/{user}/.m2/settings.xml", "root/.m2/settings.xml"],
       head=["<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<settings xmlns=\"http://maven.apache.org/SETTINGS/1.0.0\">\n", "<settings>\n  <localRepository>${user.home}/.m2/repository</localRepository>\n"],
       tail="</settings>\n")
SRV = "  <servers>\n    <server>\n      <id>‹org›-releases</id>\n%s    </server>\n  </servers>\n"
PRX = ("  <proxies>\n    <proxy>\n      <id>corp</id>\n      <active>true</active>\n      <protocol>http</protocol>\n      <host>proxy.‹domain›</host>\n"
       "      <port>3128</port>\n%s    </proxy>\n  </proxies>\n")
add(S("`~/.m2/settings.xml`", M2,
      [("`settings/servers/server/password`", SRV % "      <username>‹user›</username>\n      <password>«pw¦enc:maven¦pw¦token¦enc:maven»</password>\n"),
       ("`settings/servers/server/passphrase`", SRV % "      <privateKey>${user.home}/.ssh/id_rsa</privateKey>\n      <passphrase>«pw»</passphrase>\n"),
       ("`settings/servers/server/privateKey`", SRV % "      <username>‹user›</username>\n      <privateKey>«path=${user.home}/.ssh/id_rsa;/home/‹user›/.ssh/deploy_key»</privateKey>\n"),
       ("`settings/servers/server/username`", SRV % "      <username>«user»</username>\n      <filePermissions>664</filePermissions>\n"),
       ("`settings/proxies/proxy/password`", PRX % "      <username>‹user›</username>\n      <password>«pw»</password>\n"),
       ("`settings/proxies/proxy/username`", PRX % "      <username>«user»</username>\n      <nonProxyHosts>localhost|*.‹domain›</nonProxyHosts>\n")]))

GP = F("properties", ["gradle.properties", "home/{user}/.gradle/gradle.properties", "{app}/gradle.properties"],
       head=["org.gradle.jvmargs=-Xmx2g\norg.gradle.parallel=true\n", "# local only\nkotlin.code.style=official\n"])
add(S("`gradle.properties`", GP,
      [("`signing.password`", "signing.keyId=24875D73\nsigning.password=«pw»\n"),
       ("`signing.secretKeyRingFile`", "signing.secretKeyRingFile=«path=/home/‹user›/.gnupg/secring.gpg;~/.gnupg/secring.gpg»\n"),
       ("`signing.keyId`", "signing.keyId=«id:gpgkey»\n"),
       ("`signing.gnupg.passphrase`", "signing.gnupg.keyName=‹email›\nsigning.gnupg.passphrase=«pw»\n"),
       ("`signingKey` (사용자 정의 프로퍼티)", "signingKey=«pem:pgp|esc»\n"),
       ("`signingPassword` (사용자 정의 프로퍼티)", "signingPassword=«pw»\n"),
       ("`signingKeyId` (사용자 정의 프로퍼티)", "signingKeyId=«id:gpgkey»\n"),
       ("`systemProp.http.proxyPassword`", "systemProp.http.proxyHost=proxy.‹domain›\nsystemProp.http.proxyPassword=«pw»\nsystemProp.https.proxyPassword=«pw»\n"),
       ("`systemProp.http.proxyUser`", "systemProp.http.proxyUser=«user»\nsystemProp.https.proxyUser=«user»\n"),
       ("`gradle.wrapperPassword`", "systemProp.gradle.wrapperUser=‹user›\nsystemProp.gradle.wrapperPassword=«pw»\n"),
       ("`systemProp.gradle.wrapperUser`", "systemProp.gradle.wrapperUser=«user»\n"),
       ("참고: 저장소 자격증명은 고정 키가 없고", "‹org›RepoUsername=‹user›\n‹org›RepoPassword=«pw»\nmavenCentralPassword=«token»\n")]))

NUG = F("xml", ["NuGet.config", "{app}/nuget.config", "home/{user}/.nuget/NuGet/NuGet.Config"],
        head="<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<configuration>\n  <packageSources>\n    <add key=\"‹org›\" value=\"https://nuget.‹domain›/v3/index.json\" />\n  </packageSources>\n",
        tail="</configuration>\n")
PSC = "  <packageSourceCredentials>\n    <‹org›>\n%s    </‹org›>\n  </packageSourceCredentials>\n"
add(S("`NuGet.config`", NUG,
      [("`packageSourceCredentials/<source>/add[key=Password]`", PSC % "      <add key=\"Username\" value=\"‹user›\" />\n      <add key=\"Password\" value=\"«enc:nuget»\" />\n"),
       ("`packageSourceCredentials/<source>/add[key=ClearTextPassword]`", PSC % "      <add key=\"Username\" value=\"‹user›\" />\n      <add key=\"ClearTextPassword\" value=\"«pw¦token»\" />\n"),
       ("`packageSourceCredentials/<source>/add[key=Username]`", PSC % "      <add key=\"Username\" value=\"«user»\" />\n"),
       ("`packageSourceCredentials/<source>/add[key=ValidAuthenticationTypes]`", PSC % "      <add key=\"ValidAuthenticationTypes\" value=\"«set=basic;basic,negotiate»\" />\n"),
       ("`apikeys/add[key=<source-url>]`", "  <apikeys>\n    <add key=\"https://nuget.‹domain›/v3/index.json\" value=\"«enc:nuget»\" />\n  </apikeys>\n"),
       ("`config/add[key=http_proxy]`", "  <config>\n    <add key=\"http_proxy\" value=\"http://‹user›:«pw»@proxy.‹domain›:8080\" />\n  </config>\n"),
       ("`config/add[key=http_proxy.password]`", "  <config>\n    <add key=\"http_proxy\" value=\"http://proxy.‹domain›:8080\" />\n    <add key=\"http_proxy.user\" value=\"‹user›\" />\n"
                                                "    <add key=\"http_proxy.password\" value=\"«enc:nuget»\" />\n  </config>\n"),
       ("`clientCertificates/fileCert@password`", "  <clientCertificates>\n    <fileCert packageSource=\"‹org›\" path=\".\\certs\\client.pfx\" password=\"«enc:nuget»\" />\n"
                                                 "    <fileCert packageSource=\"‹org›-mirror\" path=\"certs/mirror.pfx\" clearTextPassword=\"«pw»\" />\n  </clientCertificates>\n")]))

add(S("Composer `auth.json`", F("json", ["{app}/auth.json", "home/{user}/.config/composer/auth.json"], head="{\n", tail="\n}\n"),
      [("`http-basic.<host>.username`", "  \"http-basic\": {\n    \"repo.‹domain›\": {\n      \"username\": \"‹user›\",\n      \"password\": \"«pw¦token»\"\n    }\n  }"),
       ("`github-oauth.<host>`", "  \"github-oauth\": {\n    \"github.com\": \"«ghp»\"\n  }"),
       ("`gitlab-oauth.<host>`", "  \"gitlab-oauth\": {\n    \"gitlab.‹domain›\": \"«hex64@TOKEN»\"\n  }"),
       ("`gitlab-token.<host>`", "  \"gitlab-token\": {\n    \"gitlab.‹domain›\": \"«glpat»\"\n  }"),
       ("`bitbucket-oauth.<host>.consumer-key`", "  \"bitbucket-oauth\": {\n    \"bitbucket.org\": {\n      \"consumer-key\": \"«rnd:alnum=18@ACCESS_KEY»\",\n      \"consumer-secret\": \"«rnd:alnum=32»\"\n    }\n  }"),
       ("`bearer.<host>`", "  \"bearer\": {\n    \"repo.‹domain›\": \"«token»\"\n  }"),
       ("`forgejo-token.<host>.username`", "  \"forgejo-token\": {\n    \"codeberg.org\": {\n      \"username\": \"«user»\",\n      \"token\": \"«hex40@TOKEN»\"\n    }\n  }"),
       ("`custom-headers.<host>[]`", "  \"custom-headers\": {\n    \"repo.‹domain›\": [\n      \"API-TOKEN: «token»\",\n      \"X-Org: ‹org›\"\n    ]\n  }")]))

add(S("`~/.gem/credentials`", F("yaml", ["home/{user}/.gem/credentials", "root/.gem/credentials"], head="---\n"),
      [("`:rubygems_api_key`", ":rubygems_api_key: «rubygems»\n"),
       ("`:<name>` 또는 `<host-url>`", ":rubygems_api_key: «rubygems»\n:‹org›: «rubygems»\nhttps://gems.‹domain›: «rnd:alnum=32»\n"),
       ("참고: `GEM_HOST_API_KEY` 환경변수", "# gem push --key ‹org›_ci (GEM_HOST_API_KEY overrides this file)\n:‹org›_ci: «rubygems»\n")]))

PJ = "scrape_configs:\n  - job_name: ‹app›\n    static_configs:\n      - targets: ['‹host›:9100']\n"
OA = "    oauth2:\n      client_id: ‹app›-scraper\n      token_url: https://sso.‹domain›/oauth2/token\n"
RW = "remote_write:\n  - url: https://prom.‹domain›/api/v1/write\n"
add(S("`prometheus.yml`", F("yaml", ["etc/prometheus/prometheus.yml", "monitoring/prometheus.yml"], head=["global:\n  scrape_interval: 15s\n", "global:\n  evaluation_interval: 30s\n  external_labels:\n    env: ‹env›\n"], quotes=YQ),
      [("`basic_auth.password`", PJ + "    basic_auth:\n      username: ‹user›\n      password: ‹q›«pw»‹q›\n"),
       ("`basic_auth.password_file`", PJ + "    basic_auth:\n      username: ‹user›\n      password_file: «path:pass»\n"),
       ("`authorization.credentials`", PJ + "    authorization:\n      type: Bearer\n      credentials: ‹q›«token¦jwt»‹q›\n"),
       ("`authorization.credentials_file`", PJ + "    authorization:\n      credentials_file: «path:token»\n"),
       ("`oauth2.client_secret`", PJ + OA + "      client_secret: ‹q›«secret»‹q›\n"),
       ("`oauth2.client_secret_file`", PJ + OA + "      client_secret_file: «path»\n"),
       ("`oauth2.client_certificate_key`", PJ + OA + "      client_certificate_key_id: ‹app›-key-1\n      client_certificate_key: |\n        «pem:rsa|indent=8¦pem:ec|indent=8»\n"),
       ("`oauth2.client_certificate_key_file`", PJ + OA + "      client_certificate_key_file: «path:key»\n"),
       ("`oauth2.endpoint_params.password`", PJ + OA + "      client_secret: «secret»\n      endpoint_params:\n        grant_type: password\n        username: ‹user›\n        password: «pw»\n"),
       ("`tls_config.key`: TLS 개인키", PJ + "    tls_config:\n      cert: |\n        «pubcert|indent=8»\n      key: |\n        «pem:ec|indent=8¦pem:rsa|indent=8»\n"),
       ("`tls_config.key_file`", PJ + "    tls_config:\n      cert_file: /etc/prometheus/client.crt\n      key_file: «path:key»\n"),
       ("`proxy_connect_header.<name>`", PJ + "    proxy_url: http://proxy.‹domain›:3128\n    proxy_connect_header:\n      Proxy-Authorization:\n        - Basic «b64up»\n"),
       ("`bearer_token` / `bearer_token_file`", [PJ + "    bearer_token: ‹q›«token»‹q›\n", PJ + "    bearer_token_file: «path:token»\n"]),
       ("`remote_write[].basic_auth`", RW + "    basic_auth:\n      username: ‹user›\n      password: «pw»\n"),
       ("`remote_write[].sigv4.secret_key`", "remote_write:\n  - url: https://aps-workspaces.‹region›.amazonaws.com/workspaces/ws-‹app›/api/v1/remote_write\n    sigv4:\n"
                                            "      region: ‹region›\n      access_key: «akid»\n      secret_key: «awssk»\n"),
       ("`remote_write[].azuread.oauth.client_secret`", [RW + "    azuread:\n      cloud: AzurePublic\n      oauth:\n        client_id: «id:uuid»\n        client_secret: «azsecret»\n        tenant_id: «id:uuid»\n",
                                                        RW + "    azuread:\n      cloud: AzurePublic\n      certificate:\n        certificate_path: /etc/prometheus/sp.pem\n        certificate_password: «pw»\n"]),
       ("`ec2_sd_configs/lightsail_sd_configs[].secret_key`", [PJ + "    ec2_sd_configs:\n      - region: ‹region›\n        access_key: «akid»\n        secret_key: «awssk»\n",
                                                               PJ + "    lightsail_sd_configs:\n      - region: ‹region›\n        access_key: «akid»\n        secret_key: «awssk»\n"]),
       ("`azure_sd_configs[].client_secret`", PJ + "    azure_sd_configs:\n      - subscription_id: «id:uuid»\n        tenant_id: «id:uuid»\n        client_id: «id:uuid»\n        client_secret: «azsecret»\n"),
       ("`openstack_sd_configs[].password`", [PJ + "    openstack_sd_configs:\n      - role: instance\n        region: RegionOne\n        identity_endpoint: https://keystone.‹domain›:5000/v3\n        username: ‹user›\n        password: «pw»\n",
                                              PJ + "    openstack_sd_configs:\n      - role: hypervisor\n        region: RegionOne\n        application_credential_id: «id:keyid»\n        application_credential_secret: «secret»\n"]),
       ("`ovhcloud_sd_configs[].application_secret`", PJ + "    ovhcloud_sd_configs:\n      - service: vps\n        endpoint: ovh-eu\n        application_key: «rnd:alnum=16@ACCESS_KEY»\n"
                                                         "        application_secret: «rnd:alnum=32»\n        consumer_key: «rnd:alnum=32@TOKEN»\n")]))


def g(key, value, file_path="file"):
    """alertmanager global.<key> and its _file variant, cycled by variant."""
    return [f"global:\n  {key}: {value}\n", f"global:\n  {key}_file: «path:{file_path}»\n"]


def rc(kind, *bodies):
    return [f"receivers:\n  - name: ‹app›-oncall\n    {kind}:\n      - " + b for b in bodies]


AMF = F("yaml", ["etc/alertmanager/alertmanager.yml", "monitoring/alertmanager.yml"], head=["route:\n  receiver: ‹app›-oncall\n", "route:\n  group_by: [alertname]\n  receiver: ‹app›-oncall\n"], quotes=YQ)
add(S("`alertmanager.yml`", AMF,
      [("`global.smtp_auth_password`", g("smtp_auth_password", "‹q›«pw»‹q›", "pass")),
       ("`global.smtp_auth_secret`", g("smtp_auth_secret", "‹q›«secret»‹q›")),
       ("`global.slack_api_url`", g("slack_api_url", "‹q›«slackhook»‹q›")),
       ("`global.slack_app_token`", g("slack_app_token", "‹q›«xoxb»‹q›", "token")),
       ("`global.victorops_api_key`", g("victorops_api_key", "«herokukey»")),
       ("`global.opsgenie_api_key`", g("opsgenie_api_key", "«herokukey»")),
       ("`global.rocketchat_token`", ["global:\n  rocketchat_api_url: https://chat.‹domain›\n  rocketchat_token: «rnd:b64url=32@TOKEN»\n  rocketchat_token_id: «id:esid»\n",
                                      "global:\n  rocketchat_token_file: «path:token»\n  rocketchat_token_id_file: «path»\n"]),
       ("`global.wechat_api_secret`", g("wechat_api_secret", "«rnd:mixed=43»")),
       ("`global.telegram_bot_token`", g("telegram_bot_token", "‹q›«tgbot»‹q›", "token")),
       ("`global.mattermost_webhook_url`", g("mattermost_webhook_url", "«mmhook»")),
       ("`receivers[].email_configs[].auth_", rc("email_configs", "to: oncall@‹domain›\n        smarthost: smtp.‹domain›:587\n        auth_username: ‹user›\n        auth_password: «pw»\n",
                                                 "to: oncall@‹domain›\n        auth_username: ‹user›\n        auth_secret: «secret»\n",
                                                 "to: oncall@‹domain›\n        auth_username: ‹user›\n        auth_password_file: «path:pass»\n")),
       ("`receivers[].slack_configs[].api_u", rc("slack_configs", "channel: '#‹app›-alerts'\n        api_url: «slackhook»\n", "channel: '#ops'\n        app_token: «xoxb»\n",
                                                 "channel: '#ops'\n        api_url_file: «path»\n")),
       ("`receivers[].pagerduty_configs[].r", rc("pagerduty_configs", "routing_key: «hex32»\n", "service_key: «hex32»\n", "routing_key_file: «path»\n")),
       ("`receivers[].opsgenie_configs[].ap", rc("opsgenie_configs", "api_key: «herokukey»\n        priority: P2\n", "api_key_file: «path»\n")),
       ("`receivers[].victorops_configs[].a", rc("victorops_configs", "api_key: «herokukey»\n        routing_key: ‹app›\n", "api_key_file: «path»\n        routing_key: ‹app›\n")),
       ("`receivers[].pushover_configs[].us", rc("pushover_configs", "user_key: «rnd:alnum=30»\n        token: «rnd:alnum=30@TOKEN»\n", "user_key_file: «path»\n        token_file: «path:token»\n")),
       ("`receivers[].rocketchat_configs[].", rc("rocketchat_configs", "channel: '#alerts'\n        token: «rnd:b64url=32@TOKEN»\n        token_id: «id:esid»\n", "channel: '#alerts'\n        token_file: «path:token»\n")),
       ("`receivers[].telegram_configs[].bo", rc("telegram_configs", "chat_id: -1001‹account›\n        bot_token: «tgbot»\n", "chat_id: -1001‹account›\n        bot_token_file: «path:token»\n")),
       ("`receivers[].wechat_configs[].api_", rc("wechat_configs", "corp_id: ww‹account›\n        api_secret: «rnd:mixed=43»\n", "corp_id: ww‹account›\n        api_secret_file: «path»\n")),
       ("`receivers[].discord_configs[].web", rc("discord_configs", "webhook_url: «discord»\n", "webhook_url_file: «path»\n")),
       ("`receivers[].mattermost_configs[].", rc("mattermost_configs", "webhook_url: «mmhook»\n", "webhook_url_file: «path»\n")),
       ("`receivers[].msteams_configs[].web", rc("msteams_configs", "webhook_url: «teams»\n", "webhook_url_file: «path»\n") + rc("msteamsv2_configs", "webhook_url: «teams»\n")),
       ("`receivers[].webhook_configs[].url", rc("webhook_configs", "url: https://hooks.‹domain›/alert?token=«token»\n", "url: «url=http://‹app›-relay:8080/alert;http://alert-bridge.‹domain›/v1»\n",
                                                 "url_file: «path»\n")),
       ("`receivers[].sns_configs[].sigv4.s", rc("sns_configs", "topic_arn: arn:aws:sns:‹region›:‹account›:‹app›-alerts\n        sigv4:\n          region: ‹region›\n          access_key: «akid»\n          secret_key: «awssk»\n")),
       ("`receivers[].*.http_config.basic_a", rc("webhook_configs", "url: https://‹app›.‹domain›/hook\n        http_config:\n          basic_auth:\n            username: ‹user›\n            password: «pw»\n",
                                                 "url: https://‹app›.‹domain›/hook\n        http_config:\n          authorization:\n            credentials: «token»\n",
                                                 "url: https://‹app›.‹domain›/hook\n        http_config:\n          oauth2:\n            client_id: alertmanager\n            client_secret: «secret»\n            token_url: https://sso.‹domain›/token\n",
                                                 "url: https://‹app›.‹domain›/hook\n        http_config:\n          tls_config:\n            key_file: «path:key»\n",
                                                 "url: https://‹app›.‹domain›/hook\n        http_config:\n          proxy_url: http://proxy.‹domain›:3128\n          proxy_connect_header:\n            Proxy-Authorization: [\"Basic «b64up»\"]\n"))]))

GI = F("ini", ["etc/grafana/grafana.ini", "conf/custom.ini", "grafana/{env}.ini"], head=["app_mode = production\ninstance_name = ‹host›\n\n[paths]\ndata = /var/lib/grafana\n\n", "[log]\nmode = console\n\n"])
add(S("`grafana.ini`", GI,
      [("`[security] admin_password`", "[security]\nadmin_user = admin\nadmin_password = «pw»\n"),
       ("`[security] secret_key`", "[security]\nsecret_key = «secret»\ncookie_secure = true\n"),
       ("`[database] password`", ["[database]\ntype = postgres\nhost = ‹host›:5432\nname = grafana\nuser = ‹user›\npassword = «pw»\n",
                                  "[database]\ntype = mysql\nhost = ‹host›:3306\nuser = ‹user›\npassword = \"\"\"«pw»\"\"\"\n"]),
       ("`[database] url`", "[database]\nurl = mysql://‹user›:«pw»@‹host›:3306/grafana\n"),
       ("`[database] client_key_path`", "[database]\nssl_mode = verify-full\nclient_key_path = «path:key»\nclient_cert_path = /etc/grafana/db-client.crt\n"),
       ("`[remote_cache] connstr`", "[remote_cache]\ntype = redis\nconnstr = addr=‹host›:6379,pool_size=100,db=0,password=«pw»,ssl=false\n"),
       ("`[smtp] password` / `user`", "[smtp]\nenabled = true\nhost = smtp.‹domain›:587\nuser = «user»\npassword = «pw»\n"),
       ("`[smtp] key_file`", "[smtp]\nenabled = true\ncert_file = /etc/grafana/smtp.crt\nkey_file = «path:key»\n"),
       ("`[auth.github|gitlab|google", ["[auth.github]\nenabled = true\nclient_id = Iv1.‹account›\nclient_secret = «hex40»\n", "[auth.gitlab]\nenabled = true\nclient_id = ‹app›-grafana\nclient_secret = «hex64»\n",
                                       "[auth.google]\nenabled = true\nclient_id = ‹account›-grafana.apps.googleusercontent.com\nclient_secret = «gocspx»\n",
                                       "[auth.azuread]\nenabled = true\nclient_id = ‹app›-grafana\nclient_secret = «azsecret»\n", "[auth.generic_oauth]\nenabled = true\nclient_id = grafana\nclient_secret = «secret»\n"]),
       ("`[auth.*] tls_client_key`", "[auth.generic_oauth]\ntls_client_cert = /etc/grafana/oauth.crt\ntls_client_key = «path:key»\n"),
       ("`[auth.jwt] key_file`", ["[auth.jwt]\nenabled = true\nheader_name = X-JWT-Assertion\nkey_file = «path:key»\n", "[auth.jwt]\nenabled = true\nheader_name = X-JWT-Assertion\nkey_value = «hmac»\n",
                                  "[auth.jwt]\nenabled = true\njwk_set_url = https://sso.‹domain›/jwks\njwk_set_bearer_token_file = «path:token»\n"]),
       ("`[server] cert_key` / `cert_pass`", "[server]\nprotocol = https\ncert_file = /etc/grafana/grafana.crt\ncert_key = «path:key»\ncert_pass = «pw»\n"),
       ("`[analytics] rudderstack_write_key`", ["[analytics]\nrudderstack_write_key = «rnd:alnum=27»\nrudderstack_data_plane_url = https://rs.‹domain›\n",
                                                "[analytics]\nposthog_token = «posthog»\n"]),
       ("`[snapshots] external_snapshot_token`", "[snapshots]\nexternal_enabled = true\nexternal_snapshot_url = https://snapshots.‹domain›\nexternal_snapshot_token = «token»\n"),
       ("`[unified_alerting] ha_redis_password`", "[unified_alerting]\nha_redis_address = ‹host›:6379\nha_redis_password = «pw»\nha_redis_sentinel_password = «pw»\n"),
       ("`[external_image_storage.webdav] password`", "[external_image_storage.webdav]\nurl = https://dav.‹domain›/grafana\nusername = ‹user›\npassword = «pw»\npublic_url = https://img.‹domain›/{{file}}\n"),
       ("`[log.frontend] api_key`", "[log.frontend]\nenabled = true\ncustom_endpoint = https://faro.‹domain›/collect\napi_key = «apikey»\n"),
       ("`[azure] user_identity_client_secret`", "[azure]\nuser_identity_enabled = true\nuser_identity_client_id = «id:uuid»\nuser_identity_client_secret = «azsecret»\n"),
       ("`ldap.toml bind_password`", "[[servers]]\nhost = \"ldap.‹domain›\"\nport = 636\nuse_ssl = true\nbind_dn = \"cn=grafana,ou=services,dc=‹org›,dc=internal\"\n"
                                    "bind_password = '«pw»'\nsearch_filter = \"(cn=%s)\"\nsearch_base_dns = [\"dc=‹org›,dc=internal\"]\n",
        [F("toml", ["etc/grafana/ldap.toml", "conf/ldap.toml"])])]))

add(S("`datadog.yaml`", F("yaml", ["etc/datadog-agent/datadog.yaml", "datadog/datadog.yaml"], head=["site: datadoghq.com\nhostname: ‹host›\n", "## agent config\nsite: datadoghq.eu\n"], quotes=YQ),
      [("`api_key`: Datadog API 키", "api_key: ‹q›«hex32»‹q›\n"),
       ("`app_key`: Application 키", "app_key: ‹q›«hex40»‹q›\n"),
       ("`proxy.https` / `proxy.http`", "proxy:\n  https: http://‹user›:«pw»@proxy.‹domain›:3128\n  http: «url=http://proxy.‹domain›:3128»\n  no_proxy:\n    - localhost\n"),
       ("`apm_config.additional_endpoints`", "apm_config:\n  additional_endpoints:\n    \"https://trace.agent.datadoghq.eu\":\n      - «hex32»\n      - «hex32»\n"
                                            "process_config:\n  additional_endpoints:\n    \"https://process.datadoghq.eu\":\n      - «hex32»\n"),
       ("`secret_backend_command`", "secret_backend_command: «cmd=/usr/local/bin/dd-secret-helper»\napi_key: «ref=ENC[api_key];ENC[dd_api_key]»\n"),
       ("참고: 출처 템플릿은 7.50.x", "api_key: «hex32»\nlogs_enabled: true\napm_config:\n  enabled: true\n")]))

add(S("`newrelic.yml`", F("yaml", ["config/newrelic.yml", "newrelic/newrelic.yml"], head=["common: &default_settings\n  app_name: ‹app›\n", "common: &default_settings\n  app_name: ‹app› (‹env›)\n  log_level: info\n"], quotes=YQ),
      [("`license_key`: 라이선스 키", "  license_key: ‹q›«nrlic»‹q›\n"),
       ("`proxy_user` / `proxy_password`", ["  proxy_host: proxy.‹domain›\n  proxy_port: 3128\n  proxy_user: «user»\n  proxy_password: «pw»\n",
                                           "  proxy_host: proxy.‹domain›\n  proxy_user: «user»\n  proxy_pass: «pw»\n"])]))

FB = F("yaml", ["etc/filebeat/filebeat.yml", "filebeat/{env}.yml"], head=["filebeat.inputs:\n- type: filestream\n  id: ‹app›-logs\n  paths:\n    - /var/log/‹app›/*.log\n", "logging.level: info\n"], quotes=YQ)
ES = "output.elasticsearch:\n  hosts: [\"https://es.‹domain›:9200\"]\n"
add(S("`filebeat.yml`", FB,
      [("`output.elasticsearch.password` / ", ES + "  username: «user»\n  password: ‹q›«pw»‹q›\n"),
       ("`output.elasticsearch.api_key`", ES + "  api_key: \"«id:esid»:«esapikey»\"\n"),
       ("`output.elasticsearch.proxy_url`", ES + "  proxy_url: http://‹user›:«pw»@proxy.‹domain›:3128\n"),
       ("`output.elasticsearch.headers`", [ES + "  headers:\n    X-Auth-Token: \"«token»\"\n", ES + "  headers:\n    Authorization: \"Bearer «jwt»\"\n"]),
       ("`output.elasticsearch.ssl.key` / `", ES + "  ssl.certificate: \"/etc/filebeat/client.crt\"\n  ssl.key: «path:key»\n  ssl.key_passphrase: ‹q›«pw»‹q›\n"),
       ("`cloud.auth`", "cloud.id: \"«id:cloudid»\"\ncloud.auth: \"elastic:«pw»\"\n"),
       ("`cloud.id`", "cloud.id: «id:cloudid»\n"),
       ("`output.logstash.ssl.key` / `ssl.k", "output.logstash:\n  hosts: [\"‹host›:5044\"]\n  ssl.certificate: /etc/filebeat/beat.crt\n  ssl.key: «path:key»\n  ssl.key_passphrase: «pw»\n"),
       ("`output.logstash.proxy_url`", "output.logstash:\n  hosts: [\"‹host›:5044\"]\n  proxy_url: socks5://‹user›:«pw»@‹ip›:1080\n"),
       ("`output.kafka.username` / `passwor", "output.kafka:\n  hosts: [\"kafka1:9092\"]\n  topic: ‹app›-logs\n  username: «user»\n  password: «pw»\n  sasl.mechanism: SCRAM-SHA-512\n")]))


def ls(section, plugin, *bodies):
    return [f"{section} {{\n  {plugin} {{\n{b}  }}\n}}\n" for b in bodies]


LS = F("logstash", ["etc/logstash/conf.d/{app}.conf", "pipeline/{app}.conf"], head=["# ‹app› pipeline\n", ""])
ESO = "    hosts => [\"https://es.‹domain›:9200\"]\n"
add(S("`logstash.conf` (플러그인 옵션)", LS,
      [("`output.elasticsearch`", ls("output", "elasticsearch", ESO + "    user => \"‹user›\"\n    password => \"«pw»\"\n    ssl_keystore_password => \"«pw»\"\n    ssl_truststore_password => \"«pw»\"\n",
                                     "    cloud_id => \"«id:cloudid»\"\n    api_key => \"«id:esid»:«esapikey»\"\n    cloud_auth => \"elastic:«pw»\"\n")),
       ("`input.elasticsearch`", ls("input", "elasticsearch", ESO + "    user => \"‹user›\"\n    password => \"«pw»\"\n    ssl_truststore_password => \"«pw»\"\n",
                                    "    api_key => \"«id:esid»:«esapikey»\"\n    cloud_auth => \"elastic:«pw»\"\n    ssl_keystore_password => \"«pw»\"\n")),
       ("`input.beats`", ls("input", "beats", "    port => 5044\n    ssl_enabled => true\n    ssl_key => \"/etc/logstash/beats.key\"\n    ssl_key_passphrase => \"«pw»\"\n")),
       ("`input.http`", ls("input", "http", "    port => 8080\n    user => \"‹user›\"\n    password => \"«pw»\"\n",
                           "    port => 8443\n    ssl_enabled => true\n    ssl_key_passphrase => \"«pw»\"\n    ssl_keystore_password => \"«pw»\"\n    ssl_truststore_password => \"«pw»\"\n")),
       ("`input.http_poller`", ls("input", "http_poller", "    urls => {\n      status => \"https://‹user›:«pw»@status.‹domain›/api\"\n    }\n    schedule => { every => \"60s\" }\n",
                                  "    urls => { health => \"https://‹app›.‹domain›/health\" }\n    user => \"‹user›\"\n    password => \"«pw»\"\n    ssl_keystore_password => \"«pw»\"\n")),
       ("`input.tcp`", ls("input", "tcp", "    port => 5000\n    ssl_enabled => true\n    ssl_key_passphrase => \"«pw»\"\n")),
       ("`input/output.kafka`", ls("output", "kafka", "    bootstrap_servers => \"kafka:9093\"\n    sasl_mechanism => \"PLAIN\"\n"
                                   "    sasl_jaas_config => \"org.apache.kafka.common.security.plain.PlainLoginModule required username='‹user›' password='«pw»';\"\n",
                                   "    bootstrap_servers => \"kafka:9093\"\n    ssl_key_password => \"«pw»\"\n    ssl_keystore_password => \"«pw»\"\n    ssl_truststore_password => \"«pw»\"\n")),
       ("`output.http`", ls("output", "http", "    url => \"https://ingest.‹domain›/v1/logs?api_key=«apikey»\"\n    http_method => \"post\"\n",
                            "    url => \"«url=https://ingest.‹domain›/v1/logs;http://collector:4318/v1/logs»\"\n    http_method => \"post\"\n    ssl_keystore_password => \"«pw»\"\n    ssl_truststore_password => \"«pw»\"\n")),
       ("`input/output.s3`", ls("output", "s3", "    bucket => \"‹app›-logs\"\n    region => \"‹region›\"\n    access_key_id => \"«akid»\"\n    secret_access_key => \"«awssk»\"\n    session_token => \"«awsst»\"\n")),
       ("`output.email`", ls("output", "email", "    to => \"oncall@‹domain›\"\n    address => \"smtp.‹domain›\"\n    username => \"‹user›\"\n    password => \"«pw»\"\n")),
       ("`output.slack`", ls("output", "slack", "    url => \"«slackhook»\"\n    channel => \"#‹app›-logs\"\n")),
       ("`input.jdbc`", ls("input", "jdbc", "    jdbc_connection_string => \"jdbc:postgresql://‹host›:5432/‹db›\"\n    jdbc_user => \"«user»\"\n    jdbc_password => \"«pw»\"\n",
                           "    jdbc_connection_string => \"jdbc:mysql://‹host›:3306/‹db›\"\n    jdbc_user => \"«user»\"\n    jdbc_password_filepath => \"«path:pass»\"\n")),
       ("`input/output.redis`", ls("input", "redis", "    host => \"‹host›\"\n    data_type => \"list\"\n    key => \"logstash\"\n    password => \"«pw»\"\n")),
       ("`input.rabbitmq`", ls("input", "rabbitmq", "    host => \"‹host›\"\n    user => \"‹user›\"\n    password => \"«pw»\"\n    ssl_certificate_password => \"«pw»\"\n")),
       ("`output.datadog`", ls("output", "datadog", "    api_key => \"«hex32»\"\n")),
       ("`output.pagerduty`", ls("output", "pagerduty", "    service_key => \"«hex32»\"\n    event_type => \"trigger\"\n"))]))

LSY = F("yaml", ["etc/logstash/logstash.yml", "config/logstash.yml"], head=["node.name: ‹host›\npath.data: /var/lib/logstash\n", "pipeline.workers: 4\n"], quotes=YQ)
add(S("`logstash.yml` / keystore (짧게)", LSY,
      [("`xpack.management.elasticsearch.pa", ["xpack.management.enabled: true\nxpack.management.elasticsearch.username: logstash_admin\nxpack.management.elasticsearch.password: ‹q›«pw»‹q›\n",
                                               "xpack.management.enabled: true\nxpack.management.elasticsearch.api_key: \"«id:esid»:«esapikey»\"\n"]),
       ("`xpack.monitoring.elasticsearch.pa", ["xpack.monitoring.enabled: true\nxpack.monitoring.elasticsearch.username: logstash_system\nxpack.monitoring.elasticsearch.password: ‹q›«pw»‹q›\n",
                                               "xpack.monitoring.enabled: true\nxpack.monitoring.elasticsearch.api_key: \"«id:esid»:«esapikey»\"\n"]),
       ("`api.auth.basic.password`", "api.auth.type: basic\napi.auth.basic.username: ‹user›\napi.auth.basic.password: ‹q›«pw»‹q›\n"),
       ("`api.ssl.keystore.password`", "api.ssl.enabled: true\napi.ssl.keystore.path: /etc/logstash/api.p12\napi.ssl.keystore.password: ‹q›«pw»‹q›\n"),
       ("keystore: `logstash-keystore`", "xpack.monitoring.elasticsearch.password: «ref=${ES_PWD};${LOGSTASH_ES_PASSWORD}»\napi.auth.basic.password: «ref=${API_PWD};${LS_API_PASSWORD}»\n")]))

# ==== 앱 프레임워크 =================================================================================================

import re as _re


def _segments(key):
    return [s.strip("[]") if s.startswith("[") else s for s in _re.split(r"\.(?![^\[]*\])", key)], key


def nest_yaml(pairs, quote="‹q›"):
    """Nested YAML for dotted keys (a [a.b] segment keeps its dots) with shared prefixes merged, in order."""
    lines, open_path = [], []
    for key, value in pairs:
        segs = [s if not s.startswith("[") else f'"{s}"' for s in _re.split(r"\.(?![^\[]*\])", key)]
        common = 0
        while common < min(len(open_path), len(segs) - 1) and open_path[common] == segs[common]:
            common += 1
        for depth in range(common, len(segs) - 1):
            lines.append("  " * depth + segs[depth] + ":")
        q = "" if value.startswith('"') and value.endswith('"') else "'" if '"' in value else quote
        lines.append("  " * (len(segs) - 1) + f"{segs[-1]}: {q}{value}{q}")
        open_path = segs[:-1]
    return "\n".join(lines) + "\n"


def sb(*pairs):
    """Spring Boot: [application.yml, application.properties] for the same settings."""
    unquote = lambda v: v[1:-1] if v.startswith('"') and v.endswith('"') else v  # noqa: E731  (YAML-only quoting)
    return [nest_yaml(pairs), "".join(f"{k.replace('[', '').replace(']', '')}={unquote(v)}\n" for k, v in pairs)]


SPRING = [F("yaml", ["src/main/resources/application.yml", "{app}/src/main/resources/application-{env}.yml", "config/application.yaml"],
            head=["server:\n  port: 8080\n", "# ‹app› ‹env›\nlogging:\n  level:\n    root: INFO\n"], quotes=YQ),
          F("properties", ["src/main/resources/application.properties", "{app}/src/main/resources/application-{env}.properties"],
            head=["server.port=8080\n", "# ‹app› ‹env›\nlogging.level.root=INFO\n"])]
DS = ("spring.datasource.url", "jdbc:postgresql://‹host›:5432/‹db›")
PEM_SPRING = "-----BEGIN"
add(S("`application.yml` / `application.properties` (Spring Boot)", SPRING,
      [("`spring.datasource.password`", sb(DS, ("spring.datasource.username", "‹user›"), ("spring.datasource.password", "«pw»"))),
       ("`spring.datasource.url`", sb(("spring.datasource.url", "jdbc:mysql://‹host›:3306/‹db›?user=‹user›&password=«pw»&useSSL=true"))),
       ("`spring.r2dbc.password`", sb(("spring.r2dbc.url", "r2dbc:postgresql://‹host›:5432/‹db›"), ("spring.r2dbc.username", "‹user›"), ("spring.r2dbc.password", "«pw»"))),
       ("`spring.data.redis.password`", sb(("spring.data.redis.host", "‹host›"), ("spring.data.redis.password", "«pw»"))),
       ("`spring.data.redis.url`", sb(("spring.data.redis.url", "redis://‹user›:«pw»@‹host›:6379"))),
       ("`spring.data.redis.sentinel.password`", sb(("spring.data.redis.sentinel.master", "mymaster"), ("spring.data.redis.sentinel.nodes", "‹host›:26379"), ("spring.data.redis.sentinel.password", "«pw»"))),
       ("`spring.mail.password`", sb(("spring.mail.host", "smtp.‹domain›"), ("spring.mail.username", "‹user›"), ("spring.mail.password", "«pw¦sendgrid»"))),
       ("`spring.mongodb.uri`", sb(("spring.mongodb.uri", "mongodb+srv://‹user›:«pw»@cluster0.‹domain›/‹db›?retryWrites=true"))),
       ("`spring.mongodb.password`", sb(("spring.mongodb.host", "‹host›"), ("spring.mongodb.username", "‹user›"), ("spring.mongodb.password", "«pw»"))),
       ("`spring.rabbitmq.password`", sb(("spring.rabbitmq.host", "‹host›"), ("spring.rabbitmq.username", "‹user›"), ("spring.rabbitmq.password", "«pw»"))),
       ("`spring.rabbitmq.ssl.key-store-password`", sb(("spring.rabbitmq.ssl.enabled", "true"), ("spring.rabbitmq.ssl.key-store", "classpath:rabbit.p12"), ("spring.rabbitmq.ssl.key-store-password", "«pw»"))),
       ("`spring.rabbitmq.ssl.trust-store-password`", sb(("spring.rabbitmq.ssl.trust-store", "classpath:trust.jks"), ("spring.rabbitmq.ssl.trust-store-password", "«pw»"))),
       ("`spring.amqp.rabbitmq.password`", sb(("spring.amqp.rabbitmq.host", "‹host›"), ("spring.amqp.rabbitmq.password", "«pw»"))),
       ("`spring.activemq.password`", sb(("spring.activemq.broker-url", "tcp://‹host›:61616"), ("spring.activemq.user", "‹user›"), ("spring.activemq.password", "«pw»"))),
       ("`spring.artemis.password`", sb(("spring.artemis.mode", "native"), ("spring.artemis.user", "‹user›"), ("spring.artemis.password", "«pw»"))),
       ("`spring.artemis.embedded.cluster-password`", sb(("spring.artemis.embedded.enabled", "true"), ("spring.artemis.embedded.cluster-password", "«pw»"))),
       ("`spring.kafka.ssl.key-password`", sb(("spring.kafka.bootstrap-servers", "‹host›:9093"), ("spring.kafka.ssl.key-password", "«pw»"))),
       ("`spring.kafka.ssl.key-store-password`", sb(("spring.kafka.ssl.key-store-location", "file:/etc/‹app›/kafka.p12"), ("spring.kafka.ssl.key-store-password", "«pw»"))),
       ("`spring.kafka.ssl.key-store-key`", ["spring:\n  kafka:\n    ssl:\n      key-store-type: PEM\n      key-store-key: |\n        «pem:pkcs8|indent=8¦pem:rsa|indent=8»\n",
                                            "spring.kafka.ssl.key-store-type=PEM\nspring.kafka.ssl.key-store-key=«pem:pkcs8|cont¦pem:rsa|esc»\n"]),
       ("`spring.kafka.ssl.trust-store-password`", sb(("spring.kafka.ssl.trust-store-location", "classpath:kafka.truststore.jks"), ("spring.kafka.ssl.trust-store-password", "«pw»"))),
       ("`spring.kafka.jaas.options.*`", sb(("spring.kafka.jaas.enabled", "true"), ("spring.kafka.jaas.login-module", "org.apache.kafka.common.security.plain.PlainLoginModule"),
                                           ("spring.kafka.jaas.options.username", "‹user›"), ("spring.kafka.jaas.options.password", "«pw»"))),
       ("`spring.kafka.properties.*`", sb(("spring.kafka.properties.[security.protocol]", "SASL_SSL"), ("spring.kafka.properties.[ssl.truststore.password]", "«pw»"),
                                         ("spring.kafka.producer.ssl.key-password", "«pw»"))),
       ("`spring.kafka.properties.sasl.jaas.config`", sb(("spring.kafka.properties.[sasl.mechanism]", "SCRAM-SHA-512"),
                                                         ("spring.kafka.properties.[sasl.jaas.config]", "org.apache.kafka.common.security.scram.ScramLoginModule required username=\"‹user›\" password=\"«pw»\";"))),
       ("`spring.security.user.password`", sb(("spring.security.user.name", "‹user›"), ("spring.security.user.password", "«pw»"))),
       ("`spring.security.oauth2.client.registration.<id>.client-secret`", sb(("spring.security.oauth2.client.registration.‹app›.client-id", "‹app›-web"),
                                                                              ("spring.security.oauth2.client.registration.‹app›.client-secret", "«secret¦gocspx¦azsecret»"))),
       ("`spring.security.oauth2.resourceserver.opaquetoken.client-secret`", sb(("spring.security.oauth2.resourceserver.opaquetoken.introspection-uri", "https://sso.‹domain›/introspect"),
                                                                                ("spring.security.oauth2.resourceserver.opaquetoken.client-id", "‹app›-rs"),
                                                                                ("spring.security.oauth2.resourceserver.opaquetoken.client-secret", "«secret»"))),
       ("`spring.security.oauth2.authorizationserver.client.<id>.registration.client-secret`",
        sb(("spring.security.oauth2.authorizationserver.client.‹app›.registration.client-id", "‹app›"),
           ("spring.security.oauth2.authorizationserver.client.‹app›.registration.client-secret", '"{noop}«secret»"'),
           ("spring.security.oauth2.authorizationserver.client.‹app›-admin.registration.client-secret", '"«hash:spring»"'))),
       ("`spring.ssl.bundle.jks.<name>.keystore.password`", sb(("spring.ssl.bundle.jks.‹app›.keystore.location", "classpath:‹app›.p12"), ("spring.ssl.bundle.jks.‹app›.keystore.password", "«pw»"))),
       ("`spring.ssl.bundle.jks.<name>.truststore.password`", sb(("spring.ssl.bundle.jks.‹app›.truststore.location", "classpath:trust.p12"), ("spring.ssl.bundle.jks.‹app›.truststore.password", "«pw»"))),
       ("`spring.ssl.bundle.jks.<name>.key.password`", sb(("spring.ssl.bundle.jks.‹app›.key.alias", "‹app›"), ("spring.ssl.bundle.jks.‹app›.key.password", "«pw»"))),
       ("`spring.ssl.bundle.pem.<name>.keystore.private-key`", ["spring:\n  ssl:\n    bundle:\n      pem:\n        ‹app›:\n          keystore:\n            certificate: classpath:tls/‹app›.crt\n"
                                                                "            private-key: |\n              «pem:pkcs8|indent=14¦pem:ec|indent=14»\n",
                                                                "spring.ssl.bundle.pem.‹app›.keystore.certificate=classpath:tls/‹app›.crt\nspring.ssl.bundle.pem.‹app›.keystore.private-key=«path=classpath:tls/‹app›.key;file:/etc/‹app›/tls.key»\n",
                                                                "spring:\n  ssl:\n    bundle:\n      pem:\n        ‹app›:\n          keystore:\n            private-key: \"base64:«pem:rsa|b64»\"\n"], [SPRING[0], SPRING[1], SPRING[0]]),
       ("`spring.ssl.bundle.pem.<name>.keystore.private-key-password`", sb(("spring.ssl.bundle.pem.‹app›.keystore.private-key", "classpath:tls/‹app›.key"),
                                                                           ("spring.ssl.bundle.pem.‹app›.keystore.private-key-password", "«pw»"),
                                                                           ("spring.ssl.bundle.pem.‹app›.truststore.private-key-password", "«pw»"))),
       ("`server.ssl.key-store-password`", sb(("server.ssl.key-store", "classpath:keystore.p12"), ("server.ssl.key-store-password", "«pw»"), ("server.ssl.key-password", "«pw»"),
                                              ("server.ssl.trust-store-password", "«pw»"))),
       ("`server.ssl.certificate-private-key`", ["server:\n  ssl:\n    certificate: classpath:tls/server.crt\n    certificate-private-key: |\n      «pem:pkcs8|indent=6¦pem:rsa|indent=6»\n",
                                                "server.ssl.certificate=classpath:tls/server.crt\nserver.ssl.certificate-private-key=«path=classpath:tls/server.key;file:/etc/‹app›/server.key»\n"]),
       ("`management.server.ssl.key-store-password`", sb(("management.server.port", "9443"), ("management.server.ssl.key-store-password", "«pw»"), ("management.server.ssl.key-password", "«pw»"))),
       ("`spring.cassandra.password`", sb(("spring.cassandra.password", "«pw»"), ("spring.couchbase.password", "«pw»"), ("spring.elasticsearch.password", "«pw»"),
                                         ("spring.ldap.password", "«pw»"), ("spring.neo4j.authentication.password", "«pw»"))),
       ("`spring.couchbase.authentication.jks.password`", sb(("spring.couchbase.authentication.jks.location", "classpath:cb.jks"), ("spring.couchbase.authentication.jks.password", "«pw»"),
                                                            ("spring.couchbase.authentication.pem.private-key-password", "«pw»"))),
       ("`spring.elasticsearch.api-key`", sb(("spring.elasticsearch.uris", "https://es.‹domain›:9200"), ("spring.elasticsearch.api-key", "«rnd:b64pad=40»"))),
       ("`spring.flyway.password`", sb(("spring.flyway.password", "«pw»"), ("spring.liquibase.password", "«pw»"), ("spring.sql.init.password", "«pw»"))),
       ("`spring.liquibase.license-key`", sb(("spring.liquibase.change-log", "classpath:db/changelog.xml"), ("spring.liquibase.license-key", "«rnd:b64pad=96»"))),
       ("`spring.sendgrid.api-key`", sb(("spring.sendgrid.api-key", "«sendgrid»"))),
       ("`spring.devtools.remote.secret`", sb(("spring.devtools.remote.secret", "«secret»"))),
       ("`spring.h2.console.settings.web-admin-password`", sb(("spring.h2.console.enabled", "true"), ("spring.h2.console.settings.web-admin-password", "«pw»"))),
       ("`management.datadog.metrics.export.api-key`", sb(("management.datadog.metrics.export.api-key", "«hex32»"), ("management.newrelic.metrics.export.api-key", "«nrak»"),
                                                         ("management.dynatrace.metrics.export.api-token", "«dtoken»"), ("management.humio.metrics.export.api-token", "«herokukey@TOKEN»"),
                                                         ("management.influx.metrics.export.token", "«rnd:b64pad=64@TOKEN»"),
                                                         ("management.prometheus.metrics.export.pushgateway.token", "«token»")))]))

RDB = F("yaml", ["config/database.yml", "{app}/config/database.yml"], head=["default: &default\n  adapter: postgresql\n  encoding: unicode\n  pool: <%= ENV.fetch(\"RAILS_MAX_THREADS\") { 5 } %>\n\n",
                                                                            "default: &default\n  adapter: mysql2\n  encoding: utf8mb4\n\n"], quotes=YQ)
add(S("`config/database.yml` (Rails)", RDB,
      [("`password`: DB 비밀번호", "production:\n  <<: *default\n  database: ‹db›\n  username: ‹user›\n  password: «pw¦ref=<%= ENV[\"%s\"] %>¦pw¦ref=<%= ENV.fetch(\"%s\") %>¦pw»\n"),
       ("`url`: DB 접속 URL", "production:\n  <<: *default\n  url: postgres://‹user›:«pw»@‹host›:5432/‹db›\n"),
       ("`<name>_DATABASE_URL` 환경변수", "production:\n  primary:\n    <<: *default\n    url: «ref=<%= ENV['PRIMARY_DATABASE_URL'] %>;<%= ENV['ANIMALS_DATABASE_URL'] %>»\n")]))

add(S("`config/master.key` (Rails)", F("raw", ["{app}/config/master.key", "config/master.key", "config/credentials/production.key"]),
      [("파일 전체: credentials 복호화 마스터 키", ["«railskey»", "«railskey»\n", "«railskey»,«railskey»"])]))

add(S("`config/credentials.yml.enc` (Rails)", F("raw", ["{app}/config/credentials.yml.enc", "config/credentials/production.yml.enc"]),
      [("암호화된 파일이라 평문 key 없음", "«enc:rails»")]))

DJ = F("python", ["{app}/settings.py", "config/settings/production.py", "{app}/{app}/settings.py"],
       head=["from pathlib import Path\n\nBASE_DIR = Path(__file__).resolve().parent.parent\nDEBUG = False\n\n", "import os\n\nALLOWED_HOSTS = [\"‹fqdn›\"]\n\n"], quotes=['"', "'"])
DB_START = "DATABASES = {\n    \"default\": {\n        \"ENGINE\": \"django.db.backends.postgresql\",\n        \"NAME\": \"‹db›\",\n"
add(S("`settings.py` (Django)", DJ,
      [("`SECRET_KEY`: 서명용 시크릿", "SECRET_KEY = ‹q›«djangokey»‹q›\n"),
       ("`SECRET_KEY_FALLBACKS`", "SECRET_KEY = os.environ[\"DJANGO_SECRET_KEY\"]\nSECRET_KEY_FALLBACKS = [\n    ‹q›«djangokey»‹q›,\n    ‹q›«djangokey»‹q›,\n]\n"),
       ("`DATABASES[\"<alias>\"][\"PASSWORD\"]`", DB_START + "        \"USER\": \"‹user›\",\n        \"PASSWORD\": ‹q›«pw»‹q›,\n        \"HOST\": \"‹host›\",\n    }\n}\n"),
       ("`DATABASES[\"<alias>\"][\"USER\"]`", DB_START + "        \"USER\": \"«user»\",\n        \"HOST\": \"‹host›\",\n    }\n}\n"),
       ("`DATABASES[\"<alias>\"][\"OPTIONS\"]`", [DB_START + "        \"OPTIONS\": {\n            \"sslmode\": \"verify-full\",\n            \"sslkey\": \"«path:key»\",\n            \"sslpassword\": ‹q›«pw»‹q›,\n        },\n    }\n}\n",
                                                 "DATABASES = {\n    \"default\": {\n        \"ENGINE\": \"django.db.backends.mysql\",\n        \"OPTIONS\": {\n            \"read_default_file\": \"«path=/etc/mysql/‹app›.cnf;/etc/‹app›/my.cnf»\",\n        },\n    }\n}\n"]),
       ("`EMAIL_HOST_PASSWORD`", "EMAIL_HOST = \"smtp.‹domain›\"\nEMAIL_HOST_USER = \"‹user›\"\nEMAIL_HOST_PASSWORD = ‹q›«pw¦sendgrid»‹q›\n"),
       ("`CACHES[\"<alias>\"][\"LOCATION\"]`", "CACHES = {\n    \"default\": {\n        \"BACKEND\": \"django.core.cache.backends.redis.RedisCache\",\n        \"LOCATION\": ‹q›redis://‹user›:«pw»@127.0.0.1:6379/1‹q›,\n    }\n}\n"),
       ("`CACHES[\"<alias>\"][\"OPTIONS\"][\"password\"]`", "CACHES = {\n    \"default\": {\n        \"BACKEND\": \"django.core.cache.backends.memcached.PyLibMCCache\",\n        \"LOCATION\": \"‹host›:11211\",\n"
                                                         "        \"OPTIONS\": {\n            \"binary\": True,\n            \"username\": ‹q›«user»‹q›,\n            \"password\": ‹q›«pw»‹q›,\n        },\n    }\n}\n"),
       ("`CACHES[\"<alias>\"][\"OPTIONS\"]`: 백엔드 옵션", "CACHES = {\n    \"default\": {\n        \"BACKEND\": \"django.core.cache.backends.redis.RedisCache\",\n        \"LOCATION\": \"redis://‹host›:6379\",\n"
                                                        "        \"OPTIONS\": {\n            \"db\": \"1\",\n            \"password\": ‹q›«pw»‹q›,\n        },\n    }\n}\n")]))

WP = F("php", ["wp-config.php", "public_html/wp-config.php", "{app}/wp-config.php"], head=["<?php\n/** ‹app› */\n", "<?php\ndefine( 'WP_DEBUG', false );\n"],
       tail="\n$table_prefix = 'wp_';\nrequire_once ABSPATH . 'wp-settings.php';\n", quotes=["'", '"'])
add(S("`wp-config.php`", WP,
      [("`DB_PASSWORD`: DB 비밀번호", "define( 'DB_NAME', '‹db›' );\ndefine( 'DB_PASSWORD', ‹q›«pw»‹q› );\n"),
       ("`AUTH_KEY`, `SECURE_AUTH_KEY`", "".join(f"define( '{k}', ‹q›«wpsalt»‹q› );\n" for k in ("AUTH_KEY", "SECURE_AUTH_KEY", "LOGGED_IN_KEY", "NONCE_KEY"))),
       ("`AUTH_SALT`, `SECURE_AUTH_SALT`", "".join(f"define( '{k}', ‹q›«wpsalt»‹q› );\n" for k in ("AUTH_SALT", "SECURE_AUTH_SALT", "LOGGED_IN_SALT", "NONCE_SALT"))),
       ("`FTP_PASS`", "define( 'FS_METHOD', 'ssh2' );\ndefine( 'FTP_USER', '‹user›' );\ndefine( 'FTP_PASS', ‹q›«pw»‹q› );\n"),
       ("`FTP_PRIKEY`", "define( 'FTP_PUBKEY', '/home/‹user›/.ssh/id_rsa.pub' );\ndefine( 'FTP_PRIKEY', ‹q›«path:ssh»‹q› );\n"),
       ("`FTP_USER`, `FTP_PUBKEY`", "define( 'FTP_USER', ‹q›«user»‹q› );\ndefine( 'FTP_PUBKEY', ‹q›«path=/home/‹user›/.ssh/id_rsa.pub;/home/‹user›/.ssh/wp_ed25519.pub»‹q› );\n"),
       ("`DB_USER`, `DB_HOST`", "define( 'DB_USER', ‹q›«user»‹q› );\ndefine( 'DB_HOST', ‹q›«set=localhost;‹host›:3306;‹ip›»‹q› );\n")]))

APS = F("json", ["{app}/appsettings.json", "{app}/appsettings.Production.json", "src/{app}/appsettings.{env}.json"],
        head=["{\n  \"Logging\": {\n    \"LogLevel\": {\n      \"Default\": \"Information\"\n    }\n  },\n  \"AllowedHosts\": \"*\",\n", "{\n"], tail="\n}\n")
add(S("`appsettings.json` (.NET)", APS,
      [("고정 스키마 없음. 프레임워크가 정한 key", "  \"‹APP›\": {\n    \"BaseUrl\": \"https://api.‹domain›\",\n    \"ApiKey\": \"«apikey»\"\n  }"),
       ("`ConnectionStrings:<name>`", ["  \"ConnectionStrings\": {\n    \"DefaultConnection\": \"Server=‹host›;Database=‹db›;User Id=‹user›;Password=«pw»;TrustServerCertificate=True\"\n  }",
                                       "  \"ConnectionStrings\": {\n    \"‹APP›\": \"Host=‹host›;Port=5432;Database=‹db›;Username=‹user›;Pwd=«pw»\"\n  }"]),
       ("`Kestrel:Certificates:Default:Password`", "  \"Kestrel\": {\n    \"Certificates\": {\n      \"Default\": {\n        \"Path\": \"«path:p12»\",\n        \"Password\": \"«pw»\"\n      }\n    }\n  }"),
       ("`Kestrel:Endpoints:<name>:Certificate:Password`", "  \"Kestrel\": {\n    \"Endpoints\": {\n      \"Https\": {\n        \"Url\": \"https://*:5001\",\n        \"Certificate\": {\n"
                                                         "          \"Path\": \"/etc/‹app›/tls.pem\",\n          \"KeyPath\": \"«path:key»\",\n          \"Password\": \"«pw»\"\n        }\n      }\n    }\n  }"),
       ("`Authentication:Schemes:Bearer:SigningKeys[]:Value`", "  \"Authentication\": {\n    \"Schemes\": {\n      \"Bearer\": {\n        \"ValidIssuer\": \"dotnet-user-jwts\",\n        \"SigningKeys\": [\n"
                                                              "          {\n            \"Id\": \"«id:gpgkey»\",\n            \"Issuer\": \"dotnet-user-jwts\",\n            \"Value\": \"«b64key32»\",\n            \"Length\": 32\n          }\n        ]\n      }\n    }\n  }"),
       ("`Authentication:Schemes:<scheme>:*`", "  \"Authentication\": {\n    \"DefaultScheme\": \"«set=Bearer;Cookies»\",\n    \"Schemes\": {\n      \"Bearer\": {\n"
                                              "        \"ValidIssuer\": \"«url=https://sso.‹domain›/realms/‹org›;https://login.microsoftonline.com/‹account›/v2.0»\",\n        \"ValidAudiences\": [\"«set=‹app›-api;api://‹app›»\"]\n      }\n    }\n  }"),
       ("`Authentication:Google:ClientSecret`", "  \"Authentication\": {\n    \"Google\": {\n      \"ClientId\": \"‹account›-web.apps.googleusercontent.com\",\n      \"ClientSecret\": \"«gocspx»\"\n    },\n"
                                               "    \"Microsoft\": {\n      \"ClientId\": \"«id:uuid»\",\n      \"ClientSecret\": \"«azsecret»\"\n    }\n  }"),
       ("`AzureAd:ClientCredentials[]:ClientSecret`", "  \"AzureAd\": {\n    \"Instance\": \"https://login.microsoftonline.com/\",\n    \"TenantId\": \"«id:uuid»\",\n    \"ClientId\": \"«id:uuid»\",\n"
                                                     "    \"ClientCredentials\": [\n      {\n        \"SourceType\": \"ClientSecret\",\n        \"ClientSecret\": \"«azsecret»\"\n      }\n    ]\n  }"),
       ("임의 사용자 정의 key", "  \"Stripe\": {\n    \"SecretKey\": \"«stripe»\"\n  },\n  \"SendGrid\": {\n    \"ApiKey\": \"«sendgrid»\"\n  }")]))

SLS = F("yaml", ["{app}/serverless.yml", "serverless.yml", "services/{app}/serverless.yml"], head=["service: ‹app›\nframeworkVersion: '4'\n", "service: ‹app›-api\n"], quotes=YQ)
FN = "functions:\n  consumer:\n    handler: src/consumer.handler\n    events:\n"
SM = "arn:aws:secretsmanager:‹region›:‹account›:secret:"
add(S("`serverless.yml` (Serverless Framework, AWS)", SLS,
      [("`provider.environment.<NAME>`", "provider:\n  name: aws\n  runtime: nodejs20.x\n  environment:\n    ‹VAR›: ‹q›«secret»‹q›\n    STAGE: ${sls:stage}\n"),
       ("`functions.<fn>.environment.<NAME>`", "functions:\n  api:\n    handler: src/handler.main\n    environment:\n      DB_PASSWORD: ‹q›«pw»‹q›\n"),
       ("`provider.apiGateway.apiKeys[].value`", "provider:\n  name: aws\n  apiGateway:\n    apiKeys:\n      - name: ‹app›-partner\n        value: «rnd:alnum=40»\n"),
       ("`provider.alb.authorizers.<name>...clientSecret`", "provider:\n  name: aws\n  alb:\n    authorizers:\n      ‹app›Auth:\n        type: oidc\n        authorizationEndpoint: https://sso.‹domain›/authorize\n"
                                                           "        clientId: ‹app›-alb\n        clientSecret: «secret¦ref=${ssm:/‹app›/alb/client-secret}»\n        issuer: https://sso.‹domain›\n"),
       ("`licenseKey`: Serverless Framework", "licenseKey: «rnd:alnum=40»\n"),
       ("`${ssm:/path}`", "provider:\n  name: aws\n  environment:\n    DB_PASSWORD: «ref=${ssm:/‹app›/‹env›/db-password};${ssm:/aws/reference/secretsmanager/‹app›/db}»\n"),
       ("`${env:NAME}`", "provider:\n  name: aws\n  environment:\n    API_TOKEN: «ref=${env:%s}»\n"),
       ("`functions.<fn>.events[].msk.saslScram512`", FN + "      - msk:\n          arn: arn:aws:kafka:‹region›:‹account›:cluster/‹app›/1a2b\n          topic: ‹app›-events\n          saslScram512: «ref=" + SM + "AmazonMSK_‹app›»\n"),
       ("`functions.<fn>.events[].kafka.accessConfigurations.saslPlainAuth`", FN + "      - kafka:\n          accessConfigurations:\n            saslScram256Auth: «ref=" + SM + "‹app›-kafka»\n"
                                                                                 "          topic: ‹app›-events\n          bootstrapServers:\n            - ‹host›:9096\n"),
       ("`functions.<fn>.events[].activemq.basicAuthArn`", FN + "      - activemq:\n          arn: arn:aws:mq:‹region›:‹account›:broker:‹app›:b-1\n          queue: ‹app›\n          basicAuthArn: «ref=" + SM + "‹app›-mq»\n"),
       ("`kmsKeyArn`", "provider:\n  name: aws\n  kmsKeyArn: «id:arn_kms»\n")]))

GAE = F("yaml", ["{app}/app.yaml", "app.yaml"], head=["runtime: python312\n", "runtime: nodejs20\ninstance_class: F2\n"], quotes=YQ)
add(S("`app.yaml` (Google App Engine)", GAE,
      [("`env_variables.<NAME>`", "env_variables:\n  ‹VAR›: ‹q›«secret»‹q›\n  DB_PASSWORD: ‹q›«pw»‹q›\n"),
       ("`build_env_variables.<NAME>`", "build_env_variables:\n  GOOGLE_NODE_RUN_SCRIPTS: ''\n  NPM_TOKEN: ‹q›«npm»‹q›\n"),
       ("그 외 고정 key 중 비밀값 전용 필드 없음", "automatic_scaling:\n  max_instances: «set=5;10;20»\nentrypoint: «cmd=gunicorn -b :$PORT main:app»\n")]))

NET = F("toml", ["netlify.toml", "{app}/netlify.toml"], head=["[build]\n  command = \"npm run build\"\n  publish = \"dist\"\n\n", "# netlify config for ‹app›\n"])
add(S("`netlify.toml`", NET,
      [("`build.environment.<NAME>`", "[build.environment]\n  NODE_VERSION = \"20\"\n  ‹VAR› = \"«secret»\"\n"),
       ("`context.<production|deploy-preview", "[context.production.environment]\n  ‹VAR› = \"«secret»\"\n\n[context.deploy-preview.environment]\n  API_TOKEN = \"«token»\"\n"),
       ("`dev.jwtSecret`", "[dev]\n  framework = \"vite\"\n  jwtSecret = \"«secret»\"\n  jwtRolePath = \"app_metadata.authorization.roles\"\n"),
       ("`template.environment.<NAME>`", "[template.environment]\n  SECRET_TOKEN = \"«desc=Secret token used to sign webhooks;Your API secret token;A long random string»\"\n"),
       ("`redirects[].signed`", "[[redirects]]\n  from = \"/api/*\"\n  to = \"https://api.‹domain›/:splat\"\n  status = 200\n  signed = \"«envname=API_SIGNATURE_TOKEN;JWS_SECRET»\"\n"),
       ("`redirects[].headers.<name>`", "[[redirects]]\n  from = \"/internal/*\"\n  to = \"https://internal.‹domain›/:splat\"\n  status = 200\n  headers = {X-Api-Key = \"«apikey»\"}\n\n"
                                       "[[headers]]\n  for = \"/admin/*\"\n  [headers.values]\n    Basic-Auth = \"‹user›:«pw»\"\n"),
       ("`dev.https.keyFile`", "[dev.https]\n  certFile = \"certs/dev.crt\"\n  keyFile = \"«path=certs/dev.key;./ssl/localhost-key.pem»\"\n")]))

VC = F("json", ["vercel.json", "{app}/vercel.json"], head=["{\n  \"version\": 2,\n", "{\n"], tail="\n}\n")
add(S("`vercel.json`", VC,
      [("`env.<NAME>`", "  \"env\": {\n    \"‹VAR›\": \"«secret¦ref=@%n»\",\n    \"API_URL\": \"https://api.‹domain›\"\n  }"),
       ("`build.env.<NAME>`", "  \"build\": {\n    \"env\": {\n      \"NPM_TOKEN\": \"«npm¦ref=@%n»\"\n    }\n  }"),
       ("그 외 비밀 전용 key 없음", "  \"rewrites\": [\n    {\n      \"source\": \"/api/(.*)\",\n      \"destination\": \"«url=https://api.‹domain›/$1;https://‹app›.‹domain›/api/$1»\"\n    }\n  ],\n"
                                 "  \"regions\": [\"«set=icn1;iad1;fra1»\"]")]))


def gsvc(**lab):
    v = lambda k, d: lab.get(k, d)  # noqa: E731
    return ('{\n  "project_info": {\n    "project_number": "' + v("project_number", "‹account›") + '",\n    "project_id": "' + v("project_id", "‹project›") + '",\n'
            '    "storage_bucket": "' + v("storage_bucket", "‹project›.appspot.com") + '"\n  },\n  "client": [\n    {\n      "client_info": {\n'
            '        "mobilesdk_app_id": "' + v("app_id", "1:‹account›:android:0a1b2c3d4e5f6789") + '",\n        "android_client_info": {\n          "package_name": "com.‹org›.‹app›"\n        }\n      },\n'
            '      "oauth_client": [\n        {\n          "client_id": "' + v("client_id", "‹account›-web.apps.googleusercontent.com") + '",\n          "client_type": 3\n        }\n      ],\n'
            '      "api_key": [\n        {\n          "current_key": "«aiza»"\n        }\n      ]\n    }\n  ],\n  "configuration_version": "1"\n}\n')


add(S("`google-services.json`", F("json", ["app/google-services.json", "android/app/google-services.json"]),
      [("`client[].api_key[].current_key`", gsvc()), ("`client[].oauth_client[].client_id`", gsvc(client_id="«id:gclient»")),
       ("`client[].client_info.mobilesdk_app_id`", gsvc(app_id="«id:appid»")),
       ("`project_info.project_id`", gsvc(project_id="«id:project»", project_number="«id=‹account›»", storage_bucket="«id=‹project›.appspot.com»")),
       ("클라이언트 시크릿/개인키 필드 없음", gsvc())]))

add(S("`firebase.json`", F("json", ["firebase.json", "{app}/firebase.json"]),
      [("비밀값을 직접 담는 key 없음", '{\n  "hosting": {\n    "public": "dist",\n    "ignore": ["firebase.json", "**/.*"]\n  },\n  "functions": {\n    "source": "«path=functions;apps/api»",\n'
                                   '    "runtime": "«set=nodejs20;python312»"\n  },\n  "firestore": {\n    "rules": "«path=firestore.rules;rules/firestore.rules»"\n  }\n}\n'),
       ("예외 참고: `FrameworksBackendOptions.secrets`", '{\n  "hosting": {\n    "source": ".",\n    "frameworksBackend": {\n      "region": "‹region›",\n      "secrets": ["«secretname=STRIPE_SECRET;API_KEY;SESSION_SECRET»"]\n    },\n'
                                                     '    "headers": [\n      {\n        "source": "/api/**",\n        "headers": [\n          {\n            "key": "X-Api-Key",\n            "value": "«apikey»"\n          }\n        ]\n      }\n    ]\n  }\n}\n'),
       ("구분: `.firebaserc`", '{\n  "projects": {\n    "default": "«id:project»"\n  },\n  "targets": {\n    "«id:project»": {\n      "hosting": {\n        "app": ["‹app›-web"]\n      }\n    }\n  }\n}\n',
        [F("json", [".firebaserc", "{app}/.firebaserc"])])]))

# ==== DB / 메시징 / 웹서버 =========================================================================================

add(S("`.my.cnf` / `my.cnf`", F("ini", ["home/{user}/.my.cnf", "etc/mysql/my.cnf", "root/.my.cnf"]),
      [("`password` ([client], [mysql]", ["[client]\nuser = ‹user›\npassword = «pw»\n", "[mysqldump]\nuser=‹user›\npassword=\"«pw»\"\n"]),
       ("`ssl-key`", "[client]\nssl-ca = /etc/mysql/ca.pem\nssl-cert = /etc/mysql/client-cert.pem\nssl-key = «path:key»\n"),
       ("`login-path`", "[mysqldump]\nlogin-path = «set=‹app›;local;‹env›»\n")]))

add(S("`.pgpass`", F("pgpass", ["home/{user}/.pgpass", "root/.pgpass", "Users/{user}/AppData/Roaming/postgresql/pgpass.conf"]),
      [("`hostname:port:database:username:password`", "‹host›:5432:‹db›:‹user›:«pw»\n*:*:*:replicator:«pw»\n")]))

RC = F("redis", ["etc/redis/redis.conf", "redis/{env}.conf"], head=["bind 127.0.0.1 -::1\nport 6379\nprotected-mode yes\n", "# ‹app› cache\ndaemonize no\n"])
TLS = "tls-port 6380\ntls-cert-file /etc/redis/tls/redis.crt\ntls-key-file /etc/redis/tls/redis.key\n"
add(S("`redis.conf`", RC,
      [("`requirepass`", ["requirepass «pw»\n", "requirepass \"«pw»\"\n"]),
       ("`masterauth`", "replicaof ‹ip› 6379\nmasterauth «pw»\n"),
       ("`masteruser`", "replicaof ‹ip› 6379\nmasteruser «user»\n"),
       ("`user <name> ... >password`", "user ‹user› on >«pw» ~cached:* +get +set\n"),
       ("`user <name> ... #<sha256hex>`", "user ‹user› on #«hash:sha256hex» ~* &* +@all\n"),
       ("`aclfile`", "aclfile «path=/etc/redis/users.acl;/usr/local/etc/redis/users.acl»\n"),
       ("`tls-key-file-pass`", TLS + "tls-key-file-pass «pw»\n"),
       ("`tls-client-key-file-pass`", TLS + "tls-client-cert-file /etc/redis/tls/client.crt\ntls-client-key-file /etc/redis/tls/client.key\ntls-client-key-file-pass «pw»\n"),
       ("`tls-key-file`, `tls-client-key-file`", "tls-port 6380\ntls-key-file «path:key»\ntls-client-key-file «path:key»\n")]))

MG = F("yaml", ["etc/mongod.conf", "mongodb/mongod-{env}.conf"], head=["storage:\n  dbPath: /var/lib/mongodb\nsystemLog:\n  destination: file\n  path: /var/log/mongodb/mongod.log\n", "processManagement:\n  fork: true\n"], quotes=YQ)
NT = "net:\n  port: 27017\n  bindIp: 0.0.0.0\n  tls:\n    mode: requireTLS\n"
KM = "security:\n  enableEncryption: true\n  kmip:\n    serverName: kmip.‹domain›\n"
LD = "security:\n  authorization: enabled\n  ldap:\n    servers: ldap.‹domain›\n    bind:\n      method: simple\n"
add(S("`mongod.conf`", MG,
      [("`security.keyFile`", "security:\n  authorization: enabled\n  keyFile: «path=/etc/mongodb/keyfile;/var/lib/mongodb/mongo-keyfile»\n"),
       ("`net.tls.certificateKeyFile`:", NT + "    certificateKeyFile: «path:cert»\n"),
       ("`net.tls.certificateKeyFilePassword`", NT + "    certificateKeyFile: /etc/ssl/mongodb.pem\n    certificateKeyFilePassword: ‹q›«pw»‹q›\n"),
       ("`net.tls.clusterFile`", NT + "    clusterFile: «path:cert»\n"),
       ("`net.tls.clusterPassword`", NT + "    clusterFile: /etc/ssl/mongodb-cluster.pem\n    clusterPassword: ‹q›«pw»‹q›\n"),
       ("`security.kmip.clientCertificatePassword`", KM + "    clientCertificateFile: /etc/mongodb/kmip-client.pem\n    clientCertificatePassword: ‹q›«pw»‹q›\n"),
       ("`security.kmip.clientCertificateFile`", KM + "    clientCertificateFile: «path:cert»\n"),
       ("`security.ldap.bind.queryUser`", LD + "      queryUser: «id:dn»\n"),
       ("`security.ldap.bind.queryPassword`", LD + "      queryUser: \"cn=mongo,ou=services,dc=‹org›,dc=internal\"\n      queryPassword: ‹q›«pw»‹q›\n")]))

ESY = F("yaml", ["etc/elasticsearch/elasticsearch.yml", "config/elasticsearch.yml"], head=["cluster.name: ‹app›-‹env›\nnode.name: ‹host›\nxpack.security.enabled: true\n", "network.host: 0.0.0.0\n"], quotes=YQ)
add(S("`elasticsearch.yml`", ESY,
      [("구분: `*.secure_*` 항목은", "xpack.security.http.ssl.enabled: true\n# password: bin/elasticsearch-keystore add xpack.security.http.ssl.keystore.secure_password\nxpack.security.http.ssl.keystore.path: «path:p12»\n"),
       ("`xpack.security.http.ssl.key_passphrase`", "xpack.security.http.ssl.key: certs/http.key\nxpack.security.http.ssl.key_passphrase: ‹q›«pw»‹q›\n"),
       ("`xpack.security.http.ssl.secure_key_passphrase`", "xpack.security.http.ssl.key: certs/http.key\nxpack.security.http.ssl.secure_key_passphrase: ‹q›«pw»‹q›\n"),
       ("`xpack.security.transport.ssl.key_passphrase`", "xpack.security.transport.ssl.key: certs/transport.key\nxpack.security.transport.ssl.key_passphrase: ‹q›«pw»‹q›\n"),
       ("`xpack.security.transport.ssl.secure_key_passphrase`", "xpack.security.transport.ssl.secure_key_passphrase: ‹q›«pw»‹q›\n"),
       ("`xpack.security.http.ssl.keystore.password`", "xpack.security.http.ssl.keystore.path: certs/http.p12\nxpack.security.http.ssl.keystore.password: ‹q›«pw»‹q›\n"),
       ("`xpack.security.http.ssl.keystore.secure_password`", "xpack.security.http.ssl.keystore.secure_password: ‹q›«pw»‹q›\n"),
       ("`xpack.security.http.ssl.keystore.key_password`", "xpack.security.http.ssl.keystore.key_password: ‹q›«pw»‹q›\n"),
       ("`xpack.security.http.ssl.keystore.secure_key_password`", "xpack.security.http.ssl.keystore.secure_key_password: ‹q›«pw»‹q›\n"),
       ("`xpack.security.http.ssl.truststore.password` / `.secure_password`", ["xpack.security.http.ssl.truststore.password: ‹q›«pw»‹q›\n", "xpack.security.http.ssl.truststore.secure_password: ‹q›«pw»‹q›\n"]),
       ("`xpack.security.transport.ssl.keystore.password`", ["xpack.security.transport.ssl.keystore.password: ‹q›«pw»‹q›\nxpack.security.transport.ssl.keystore.key_password: ‹q›«pw»‹q›\n",
                                                            "xpack.security.transport.ssl.keystore.secure_password: ‹q›«pw»‹q›\nxpack.security.transport.ssl.truststore.password: ‹q›«pw»‹q›\n",
                                                            "xpack.security.transport.ssl.keystore.secure_key_password: ‹q›«pw»‹q›\nxpack.security.transport.ssl.truststore.secure_password: ‹q›«pw»‹q›\n"]),
       ("`xpack.security.authc.realms.ldap.<name>.secure_bind_password`", "xpack.security.authc.realms.ldap.ldap1.url: ldaps://ldap.‹domain›:636\nxpack.security.authc.realms.ldap.ldap1.bind_dn: cn=es,dc=‹org›,dc=internal\n"
                                                                         "xpack.security.authc.realms.ldap.ldap1.secure_bind_password: ‹q›«pw»‹q›\n"),
       ("`xpack.security.http.ssl.key`, `xp", "xpack.security.http.ssl.key: «path:key»\nxpack.security.transport.ssl.key: «path:key»\n")]))

KB = F("yaml", ["etc/kibana/kibana.yml", "config/kibana.yml"], head=["server.port: 5601\nserver.host: \"0.0.0.0\"\nelasticsearch.hosts: [\"https://es.‹domain›:9200\"]\n", "server.name: ‹host›\n"], quotes=YQ)
add(S("`kibana.yml`", KB,
      [("`elasticsearch.password`", "elasticsearch.username: kibana_system\nelasticsearch.password: ‹q›«pw»‹q›\n"),
       ("`elasticsearch.serviceAccountToken`", "elasticsearch.serviceAccountToken: ‹q›«estoken»‹q›\n"),
       ("`elasticsearch.username`", "elasticsearch.username: «user»\n"),
       ("`elasticsearch.ssl.keyPassphrase`", "elasticsearch.ssl.certificate: /etc/kibana/client.crt\nelasticsearch.ssl.key: /etc/kibana/client.key\nelasticsearch.ssl.keyPassphrase: ‹q›«pw»‹q›\n"),
       ("`elasticsearch.ssl.keystore.password`", "elasticsearch.ssl.keystore.path: /etc/kibana/es-client.p12\nelasticsearch.ssl.keystore.password: ‹q›«pw»‹q›\n"),
       ("`elasticsearch.ssl.truststore.password`", "elasticsearch.ssl.truststore.path: /etc/kibana/es-trust.p12\nelasticsearch.ssl.truststore.password: ‹q›«pw»‹q›\n"),
       ("`elasticsearch.ssl.key`", "elasticsearch.ssl.key: «path:key»\n"),
       ("`server.ssl.keyPassphrase`", "server.ssl.enabled: true\nserver.ssl.key: /etc/kibana/kibana.key\nserver.ssl.keyPassphrase: ‹q›«pw»‹q›\n"),
       ("`server.ssl.keystore.password`", "server.ssl.keystore.path: /etc/kibana/kibana.p12\nserver.ssl.keystore.password: ‹q›«pw»‹q›\n"),
       ("`server.ssl.truststore.password`", "server.ssl.truststore.path: /etc/kibana/trust.p12\nserver.ssl.truststore.password: ‹q›«pw»‹q›\n"),
       ("`server.ssl.key`", "server.ssl.enabled: true\nserver.ssl.key: «path:key»\n"),
       ("`xpack.encryptedSavedObjects.encryptionKey`", "xpack.encryptedSavedObjects.encryptionKey: ‹q›«rnd:alnum=32¦hex32»‹q›\n"),
       ("`xpack.security.encryptionKey`", "xpack.security.encryptionKey: ‹q›«rnd:alnum=40¦hex32»‹q›\n"),
       ("`xpack.reporting.encryptionKey`", "xpack.reporting.encryptionKey: ‹q›«rnd:alnum=36¦hex32»‹q›\n"),
       ("참고: 위 평문 항목 다수는 kibana-keystore", "elasticsearch.password: «ref=${ES_PASSWORD};${KIBANA_SYSTEM_PASSWORD}»\nxpack.security.encryptionKey: «ref=${KIBANA_ENCRYPTION_KEY}»\n")]))

RMQ = F("sysctl", ["etc/rabbitmq/rabbitmq.conf", "rabbitmq/{env}.conf"], head=["listeners.tcp.default = 5672\nloopback_users.guest = false\n", "# ‹app› broker\n"])
add(S("`rabbitmq.conf`", RMQ,
      [("`default_user`", "default_user = «user»\n"),
       ("`default_pass`", "default_user = ‹user›\ndefault_pass = «pw¦enc:rabbit»\n"),
       ("`default_users.<name>.password`", "default_users.‹user›.password = «pw»\ndefault_users.‹user›.vhost_pattern = ^/\ndefault_users.‹user›.tags = administrator\n"),
       ("`stomp.default_user` / `stomp.defa", "stomp.default_user = «user»\nstomp.default_pass = «pw»\n"),
       ("`ssl_options.password`", "listeners.ssl.default = 5671\nssl_options.keyfile = /etc/rabbitmq/server.key\nssl_options.password = «pw¦enc:rabbit»\n"),
       ("`ssl_options.keyfile`", "ssl_options.certfile = /etc/rabbitmq/server.crt\nssl_options.keyfile = «path:key»\n"),
       ("`management.ssl.keyfile`, `prometh", "management.ssl.port = 15671\nmanagement.ssl.keyfile = «path:key»\nprometheus.ssl.keyfile = «path:key»\n"),
       ("`management.credential_encryption_", "management.credential_encryption_secret = «secret»\n")]))

KS = F("properties", ["etc/kafka/server.properties", "config/server.properties", "kafka/{env}/server.properties"], head=["broker.id=‹idx›\nlisteners=SASL_SSL://:9093\n", "process.roles=broker,controller\nnode.id=‹idx›\n"])
JAAS = "org.apache.kafka.common.security.scram.ScramLoginModule required username=\"‹user›\" password=\"«pw»\";"
add(S("Kafka `server.properties`", KS,
      [("`ssl.keystore.password`", "ssl.keystore.location=/etc/kafka/ssl/kafka.keystore.jks\nssl.keystore.password=«pw»\n"),
       ("`ssl.key.password`", "ssl.key.password=«pw»\n"),
       ("`ssl.truststore.password`", "ssl.truststore.location=/etc/kafka/ssl/kafka.truststore.jks\nssl.truststore.password=«pw»\n"),
       ("`ssl.keystore.key`", "ssl.keystore.type=PEM\nssl.keystore.certificate.chain=/etc/kafka/ssl/chain.pem\nssl.keystore.key=«pem:pkcs8|cont¦pem:enc|cont¦pem:rsa|esc»\n"),
       ("`ssl.keystore.location`", "ssl.keystore.location=«path:jks»\n"),
       ("`sasl.jaas.config`", "sasl.enabled.mechanisms=SCRAM-SHA-512\nsasl.jaas.config=" + JAAS + "\n"),
       ("`listener.name.<listener>.<mechani", "listener.name.sasl_ssl.plain.sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule required \\\n"
                                              "    username=\"admin\" password=\"«pw»\" \\\n    user_admin=\"«pw»\" \\\n    user_‹user›=\"«pw»\";\n"),
       ("`sasl.oauthbearer.client.credentia", "sasl.mechanism=OAUTHBEARER\nsasl.oauthbearer.token.endpoint.url=https://sso.‹domain›/token\nsasl.oauthbearer.client.credentials.client.id=‹app›\n"
                                              "sasl.oauthbearer.client.credentials.client.secret=«secret»\n"),
       ("`sasl.oauthbearer.assertion.private.key.file`", "sasl.oauthbearer.assertion.private.key.file=«path:key»\n"),
       ("`sasl.oauthbearer.assertion.private.key.passphrase`", "sasl.oauthbearer.assertion.private.key.file=/etc/kafka/assertion.pem\nsasl.oauthbearer.assertion.private.key.passphrase=«pw»\n")]))

JS = F("jaas", ["etc/kafka/kafka_server_jaas.conf", "config/jaas.conf", "etc/kafka/client_jaas.conf"])
add(S("JAAS `.conf`", JS,
      [("`org.apache.kafka.common.security.plain.PlainLoginModule`의", "KafkaClient {\n  org.apache.kafka.common.security.plain.PlainLoginModule required\n  username=\"‹user›\"\n  password=\"«pw»\";\n};\n"),
       ("같은 모듈 서버측 `user_<name>=", "KafkaServer {\n  org.apache.kafka.common.security.plain.PlainLoginModule required\n  username=\"admin\"\n  password=\"«pw»\"\n"
                                     "  user_admin=\"«pw»\"\n  user_‹user›=\"«pw»\";\n};\n"),
       ("`org.apache.kafka.common.security.scram.ScramLoginModule`의", "KafkaClient {\n  org.apache.kafka.common.security.scram.ScramLoginModule required\n  username=\"‹user›\"\n  password=\"«pw»\";\n};\n"),
       ("`com.sun.security.auth.module.Krb5LoginModule`의 `keyTab`", "KafkaServer {\n  com.sun.security.auth.module.Krb5LoginModule required\n  useKeyTab=true\n  storeKey=true\n"
                                                                    "  keyTab=\"«path:keytab»\"\n  principal=\"kafka/‹fqdn›@‹ORG›.INTERNAL\";\n};\n"),
       ("`Krb5LoginModule`의 `principal`", "Client {\n  com.sun.security.auth.module.Krb5LoginModule required\n  useKeyTab=true\n  keyTab=\"/etc/security/keytabs/zk.keytab\"\n  principal=\"«id:principal»\";\n};\n"),
       ("`Krb5LoginModule`: 평문 `password` 옵", "Client {\n  com.sun.security.auth.module.Krb5LoginModule required\n  useTicketCache=«set=true;false»\n  doNotPrompt=«set=false;true»\n  tryFirstPass=«set=true»;\n};\n")]))

NG = F("nginx", ["etc/nginx/nginx.conf", "etc/nginx/conf.d/{app}.conf", "nginx/sites-available/{app}"],
       head=["user nginx;\nworker_processes auto;\n\nhttp {\n", "events {}\n\nhttp {\n  sendfile on;\n"], tail="}\n")
SV = "  server {\n    listen 443 ssl;\n    server_name ‹fqdn›;\n"
add(S("`nginx.conf`", NG,
      [("`auth_basic_user_file`", SV + "    location /admin {\n      auth_basic \"Restricted\";\n      auth_basic_user_file «path:htpasswd»;\n    }\n  }\n"),
       ("`ssl_certificate_key`", SV + "    ssl_certificate /etc/nginx/tls/‹app›.crt;\n    ssl_certificate_key «path:key»;\n  }\n"),
       ("`ssl_password_file`", SV + "    ssl_certificate_key /etc/nginx/tls/‹app›.key;\n    ssl_password_file «path:pass»;\n  }\n"),
       ("`proxy_ssl_certificate_key`", SV + "    location / {\n      proxy_pass https://backend;\n      proxy_ssl_certificate /etc/nginx/client.crt;\n      proxy_ssl_certificate_key «path:key»;\n    }\n  }\n"),
       ("`proxy_ssl_password_file`", SV + "    location / {\n      proxy_pass https://backend;\n      proxy_ssl_password_file «path:pass»;\n    }\n  }\n"),
       ("`ssl_session_ticket_key`", SV + "    ssl_session_tickets on;\n    ssl_session_ticket_key «path=/etc/nginx/ticket.key;/etc/nginx/tls/ticket_‹env›.key»;\n  }\n"),
       ("`proxy_set_header Authorization ..", [SV + "    location /api/ {\n      proxy_pass http://‹app›:8080;\n      proxy_set_header Authorization \"Basic «b64up»\";\n    }\n  }\n",
                                               SV + "    location /api/ {\n      proxy_pass http://‹app›:8080;\n      proxy_set_header Authorization \"Bearer «token»\";\n    }\n  }\n"])]))

add(S("`.htpasswd`", F("htpasswd", ["etc/nginx/.htpasswd", "etc/apache2/.htpasswd", "srv/{app}/.htpasswd"]),
      [("`user:hash`", "‹user›:«hash:apr1¦hash:bcrypt¦hash:sha¦hash:crypt¦hash:apr1»\nadmin:«hash:bcrypt¦hash:sha¦hash:apr1¦hash:apr1¦hash:crypt»\n")]))

HA = F("haproxy", ["etc/haproxy/haproxy.cfg", "haproxy/{env}.cfg"], head=["global\n    log /dev/log local0\n    maxconn 4096\n\ndefaults\n    mode http\n    timeout connect 5s\n\n", "defaults\n    mode http\n\n"])
add(S("`haproxy.cfg`", HA,
      [("`stats auth <user>:<passwd>`", "listen stats\n    bind *:8404\n    stats enable\n    stats uri /stats\n    stats auth ‹user›:«pw»\n"),
       ("`user <name> password", "userlist ‹app›_users\n    user ‹user› password «hash:sha512crypt¦hash:sha256crypt¦hash:bcrypt»\n"),
       ("`user <name> insecure", "userlist ‹app›_users\n    user ‹user› insecure-password «pw»\n"),
       ("`bind ... crt <file>` / `crt-list`", "frontend https\n    bind *:443 ssl crt «path=/etc/haproxy/certs/‹app›.pem;/etc/ssl/private/‹fqdn›.pem» crt-list «path=/etc/haproxy/crt-list.txt»\n"),
       ("`ssl-load-extra-files`", "global\n    ssl-load-extra-files «set=key;bundle sctl;all»\n"),
       ("`http-request set-header Authoriza", ["backend api\n    http-request set-header Authorization \"Bearer «token»\"\n    server api1 ‹ip›:8080\n",
                                              "backend api\n    http-request set-header Authorization \"Basic «b64up»\"\n    server api1 ‹ip›:8080\n"])]))

TR = F("yaml", ["etc/traefik/traefik.yml", "traefik/traefik.yaml"], head=["entryPoints:\n  web:\n    address: \":80\"\n  websecure:\n    address: \":443\"\n", "log:\n  level: INFO\n"], quotes=YQ)
ACME = "certificatesResolvers:\n  le:\n    acme:\n      email: ops@‹domain›\n"
MW = "http:\n  middlewares:\n    ‹app›-auth:\n"
add(S("`traefik.yml`", TR,
      [("`certificatesResolvers.<name>.acme.eab.hmacEncoded`", ACME + "      storage: /letsencrypt/acme.json\n      eab:\n        kid: ‹app›-kid\n        hmacEncoded: ‹q›«hmac»‹q›\n"),
       ("`certificatesResolvers.<name>.acme.eab.kid`", ACME + "      eab:\n        kid: «id:kid»\n"),
       ("`certificatesResolvers.<name>.acme.storage`", ACME + "      storage: «path=/letsencrypt/acme.json;acme.json;/data/acme.json»\n"),
       ("`certificatesResolvers.<name>.acme.dnsChallenge.provider`", ACME + "      dnsChallenge:\n        provider: «set=cloudflare;route53;digitalocean;gcloud»\n"),
       ("`providers.consul.token` 등 KV", "providers:\n  consul:\n    endpoints:\n      - \"‹host›:8500\"\n    token: ‹q›«herokukey@TOKEN»‹q›\n"),
       ("`providers.docker.username` / `pas", "providers:\n  docker:\n    endpoint: tcp://‹host›:2376\n    username: ‹user›\n    password: ‹q›«pw»‹q›\n  consul:\n    tls:\n      key: «path:key»\n"),
       ("`providers.http.tls.key`", "providers:\n  http:\n    endpoint: https://config.‹domain›/traefik\n    tls:\n      cert: /etc/traefik/http.crt\n      key: «path:key»\n"),
       ("`providers.kubernetesCRD.token`", "providers:\n  kubernetesCRD:\n    endpoint: https://‹ip›:6443\n    token: ‹q›«jwt»‹q›\n"),
       ("`metrics.influxDB2.token`", ["metrics:\n  influxDB2:\n    address: http://influx.‹domain›:8086\n    org: ‹org›\n    bucket: traefik\n    token: ‹q›«rnd:b64pad=64@TOKEN»‹q›\n",
                                      "metrics:\n  influxDB2:\n    address: http://influx.‹domain›:8086\n    token: «path:token»\n"]),
       ("`metrics.otlp.http.headers.<name>`", ["metrics:\n  otlp:\n    http:\n      endpoint: https://otlp.‹domain›/v1/metrics\n      headers:\n        Authorization: Bearer «token»\n",
                                               "metrics:\n  otlp:\n    grpc:\n      endpoint: otlp.‹domain›:4317\n      headers:\n        X-Api-Key: «apikey»\n"]),
       ("`metrics.prometheus`, `metrics.dat", "metrics:\n  prometheus:\n    entryPoint: «set=metrics;traefik»\n    addRoutersLabels: «set=true;false»\n"),
       ("`http.middlewares.<name>.basicAuth", MW + "      basicAuth:\n        users:\n          - \"‹user›:«hash:apr1¦hash:bcrypt»\"\n          - \"admin:«hash:bcrypt¦hash:apr1»\"\n"),
       ("`basicAuth.usersFile`", MW + "      basicAuth:\n        usersFile: «path:htpasswd»\n"),
       ("`http.middlewares.<name>.digestAut", [MW + "      digestAuth:\n        users:\n          - \"‹user›:traefik:«hash:md5hex»\"\n", MW + "      digestAuth:\n        usersFile: «path=/etc/traefik/.htdigest»\n"]),
       ("`api.insecure`, `api.dashboard`", "api:\n  insecure: «set=true;false»\n  dashboard: «set=true»\n"),
       ("`experimental.plugins.<name>.modul", "experimental:\n  plugins:\n    ‹app›:\n      moduleName: «set=github.com/‹org›/traefik-‹app›»\n      version: «set=v1.2.‹idx›;v0.9.0»\n")]))


def acme(**lab):
    v = lambda k, d: lab.get(k, d)  # noqa: E731
    return ('{\n  "' + v("resolver", "le") + '": {\n    "Account": {\n      "Email": "' + v("email", "ops@‹domain›") + '",\n      "Registration": {\n'
            '        "body": {\n          "status": "valid",\n          "contact": ["mailto:ops@‹domain›"]\n        },\n'
            '        "uri": "' + v("uri", "https://acme-v02.api.letsencrypt.org/acme/acct/‹account›") + '"\n      },\n'
            '      "PrivateKey": "«derkey»",\n      "KeyType": "4096"\n    },\n    "Certificates": [\n      {\n        "domain": {\n'
            '          "main": "' + v("domain", "‹fqdn›") + '"\n        },\n        "certificate": "' + v("cert", "LS0tLS1CRUdJTiBDRVJUSUZJQ0FURS0tLS0tCk1JSUZ...") + '",\n'
            '        "key": "«pem:rsa|b64¦pem:ec|b64»",\n        "Store": "default"\n      }\n    ]\n  }\n}\n')


add(S("`acme.json`", F("json", ["letsencrypt/acme.json", "data/acme.json", "etc/traefik/acme.json"]),
      [("JSON 구조는 소스 기준", acme(resolver="«set=le;letsencrypt;‹org›-acme»", cert="«pubcert|b64»")),
       ("`Account.PrivateKey`", acme(cert="«pubcert|b64»")),
       ("`Account.Email`, `Account.Registration`", acme(email="«id:email»", uri="«id=https://acme-v02.api.letsencrypt.org/acme/acct/‹account›»", cert="«pubcert|b64»")),
       ("`Certificates[].key`", acme(cert="«pubcert|b64»")),
       ("`Certificates[].certificate`", acme(cert="«pubcert|b64»")),
       ("`Certificates[].domain`", acme(domain="«set=‹fqdn›;*.‹domain›»", cert="«pubcert|b64»"))]))

HT = F("apache", ["etc/httpd/conf/httpd.conf", "etc/apache2/sites-available/{app}.conf"], head=["ServerRoot \"/etc/httpd\"\nListen 443\nLoadModule ssl_module modules/mod_ssl.so\n\n", "ServerName ‹fqdn›\n\n"])
VH = "<VirtualHost *:443>\n    ServerName ‹fqdn›\n    SSLEngine on\n"
add(S("`httpd.conf`", HT,
      [("`SSLCertificateKeyFile`", VH + "    SSLCertificateFile /etc/pki/tls/certs/‹app›.crt\n    SSLCertificateKeyFile «path:key»\n</VirtualHost>\n"),
       ("`SSLPassPhraseDialog`", "SSLPassPhraseDialog «set=builtin;exec:/usr/libexec/httpd-ssl-pass-dialog;|/usr/local/bin/ssl-pass»\n"),
       ("`SSLProxyMachineCertificateFile`", VH + "    SSLProxyEngine on\n    SSLProxyMachineCertificateFile «path:cert»\n</VirtualHost>\n"),
       ("`SSLSessionTicketKeyFile`", "SSLSessionTicketKeyFile «path=/etc/httpd/ticket.key;/etc/apache2/tls/ticket.key»\n"),
       ("`AuthUserFile`: 해시 파일경로", "<Location /admin>\n    AuthType Basic\n    AuthName \"Admin\"\n    AuthUserFile «path:htpasswd»\n    Require valid-user\n</Location>\n"),
       ("`AuthDigestProvider` + `AuthUserFi", "<Location /private>\n    AuthType Digest\n    AuthName \"‹app›\"\n    AuthDigestProvider file\n    AuthUserFile «path=/etc/httpd/.htdigest;/etc/apache2/digest-‹app›»\n    Require valid-user\n</Location>\n"),
       ("`AuthLDAPBindDN`", "<Location /intranet>\n    AuthType Basic\n    AuthBasicProvider ldap\n    AuthLDAPURL ldaps://ldap.‹domain›/ou=people,dc=‹org›,dc=internal?uid\n    AuthLDAPBindDN \"«id:dn»\"\n</Location>\n"),
       ("`AuthLDAPBindPassword`", "<Location /intranet>\n    AuthType Basic\n    AuthBasicProvider ldap\n    AuthLDAPBindDN \"cn=httpd,ou=services,dc=‹org›,dc=internal\"\n    AuthLDAPBindPassword «pw»\n</Location>\n"),
       ("`ProxyRemote` / `ProxyRemoteMatch`", "ProxyRequests On\nProxyRemote \"*\" \"http://proxy.‹domain›:3128\" \"‹user›:«pw»\"\n"),
       ("`RequestHeader set Authorization .", ["<Location /api>\n    RequestHeader set Authorization \"Basic «b64up»\"\n    ProxyPass http://‹app›:8080/\n</Location>\n",
                                               "<Location /api>\n    RequestHeader set Authorization \"Bearer «token»\"\n    ProxyPass http://‹app›:8080/\n</Location>\n"])]))

# ==== 네트워크 / 키 파일 / OS ======================================================================================

WG = F("ini", ["etc/wireguard/wg0.conf", "etc/wireguard/{app}.conf"])
PEER = "\n[Peer]\nPublicKey = «pubkey:raw»\nAllowedIPs = 10.8.0.0/24\nEndpoint = vpn.‹domain›:51820\n"
add(S("`wg0.conf`", WG,
      [("`[Interface] PrivateKey`", "[Interface]\nAddress = 10.8.0.‹idx›/24\nListenPort = 51820\nPrivateKey = «wgpriv»\n" + PEER),
       ("`[Peer] PresharedKey`", "[Interface]\nAddress = 10.8.0.‹idx›/24\nPrivateKey = «wgpriv»\n" + PEER + "PresharedKey = «b64key32»\n"),
       ("`PreUp` / `PostUp` / `PreDown`", ["[Interface]\nAddress = 10.8.0.1/24\nPostUp = wg set %i private-key «path=/etc/wireguard/‹app›.key;/etc/wireguard/private.key» && iptables -A FORWARD -i %i -j ACCEPT\n"
                                         "PostDown = iptables -D FORWARD -i %i -j ACCEPT\n",
                                         "[Interface]\nAddress = 10.8.0.1/24\nPreUp = wg set %i private-key <(echo «wgpriv»)\nPostDown = ip link del %i\n"])]))

OV = F("ovpn", ["etc/openvpn/client/{app}.ovpn", "home/{user}/vpn/{org}-{env}.ovpn", "client.ovpn"],
       head=["client\ndev tun\nproto udp\nremote vpn.‹domain› 1194\nresolv-retry infinite\nnobind\n", "client\ndev tun\nremote ‹ip› 443 tcp\ncipher AES-256-GCM\n"])
add(S("`*.ovpn`", OV,
      [("`<key>`: 개인키 인라인", "<ca>\n«pubcert»\n</ca>\n<cert>\n«pubcert»\n</cert>\n<key>\n«pem:pkcs8¦pem:rsa¦pem:ec»\n</key>\n"),
       ("`<pkcs12>`: PKCS#12 번들 인라인", "<pkcs12>\n«p12|wrap64»\n</pkcs12>\n"),
       ("`<tls-auth>`: 정적 HMAC 키", "key-direction 1\n<tls-auth>\n«ovpnstatic»\n</tls-auth>\n"),
       ("`<tls-crypt>`: tls-crypt 정적 키", "<tls-crypt>\n«ovpnstatic»\n</tls-crypt>\n"),
       ("`<tls-crypt-v2>`", "<tls-crypt-v2>\n«tlscv2»\n</tls-crypt-v2>\n"),
       ("`<auth-user-pass>`", "<auth-user-pass>\n‹user›\n«pw»\n</auth-user-pass>\n"),
       ("`<http-proxy-user-pass>`", "http-proxy proxy.‹domain› 3128 auto\n<http-proxy-user-pass>\n‹user›\n«pw»\n</http-proxy-user-pass>\n"),
       ("`auth-user-pass [file]`", "auth-user-pass «path=/etc/openvpn/‹app›.auth;credentials.txt;/etc/openvpn/client/login.conf»\n"),
       ("`askpass [file]`", "askpass «path:pass»\n"),
       ("`tls-auth file [dir]`", ["tls-auth «path=ta.key;/etc/openvpn/ta.key» 1\n", "tls-crypt «path=/etc/openvpn/tc.key;tc.key»\n", "tls-crypt-v2 «path=/etc/openvpn/client-tc2.key»\n",
                                  "key «path:key»\n", "pkcs12 «path:p12»\n"]),
       ("`auth-gen-token-secret file`", "auth-gen-token 3600\nauth-gen-token-secret «path=/etc/openvpn/server/token.key;/etc/openvpn/auth-token.key»\n"),
       ("`management IP port pw-file`", "management 127.0.0.1 7505 «path:pass»\n"),
       ("`secret file [direction]`", ["secret «path=static.key;/etc/openvpn/static.key» 1\n", "<secret>\n«ovpnstatic»\n</secret>\n"])]))

IP = F("ipsec", ["etc/ipsec.secrets", "etc/strongswan/ipsec.secrets", "etc/ipsec.d/{app}.secrets"], head=["# /etc/ipsec.secrets - strongSwan IPsec secrets file\n", ""])
add(S("`ipsec.secrets`", IP,
      [("`[selector] : PSK <secret>`", ["‹ip› %any : PSK \"«pw»\"\n", "vpn.‹domain› : PSK 0x«hex64»\n", "%any : PSK 0s«b64key32»\n"]),
       ("`: RSA <file> [passphrase | %prompt]`", [": RSA «path=/etc/ipsec.d/private/‹host›.pem;‹host›Key.pem» \"«pw»\"\n", ": RSA «path=/etc/ipsec.d/private/‹host›.pem» «set=%prompt»\n"]),
       ("`: ECDSA <file> [passphrase | %prompt]`", [": ECDSA «path=/etc/swanctl/ecdsa/‹host›.pem;‹host›-ec.pem» \"«pw»\"\n", ": ECDSA «path=/etc/swanctl/ecdsa/‹host›.pem» «set=%prompt»\n"]),
       ("`: P12 <file> [passphrase | %prompt]`", [": P12 «path=/etc/ipsec.d/private/‹user›.p12;‹user›.p12» \"«pw»\"\n", ": P12 «path=/etc/ipsec.d/private/‹user›.p12» «set=%prompt»\n"]),
       ("`<id> : EAP <secret>`", "‹user› : EAP \"«pw»\"\n"),
       ("`<id> : XAUTH <secret>`", "‹user› : XAUTH \"«pw»\"\n"),
       ("`<id> : NTLM <secret>`", "‹user› : NTLM «hash:ntlm»\n"),
       ("`: PIN %smartcard", ": PIN %smartcard1@opensc:45 «pin»\n")]))

WPA = F("wpa", ["etc/wpa_supplicant/wpa_supplicant.conf", "etc/wpa_supplicant/wpa_supplicant-wlan0.conf"], head=["ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\nupdate_config=1\ncountry=KR\n\n", "ctrl_interface=/run/wpa_supplicant\n\n"])
EAP = "network={\n\tssid=\"‹org›-corp\"\n\tkey_mgmt=WPA-EAP\n"
add(S("`wpa_supplicant.conf`", WPA,
      [("`psk`: WPA PSK", ["network={\n\tssid=\"‹org›-‹env›\"\n\tpsk=\"«pw»\"\n}\n", "network={\n\tssid=\"‹org›-iot\"\n\tpsk=«hex64»\n}\n"]),
       ("`sae_password`", "network={\n\tssid=\"‹org›\"\n\tkey_mgmt=SAE\n\tsae_password=\"«pw»\"\n\tieee80211w=2\n}\n"),
       ("`wep_key0` ~ `wep_key3`", "network={\n\tssid=\"legacy-‹idx›\"\n\tkey_mgmt=NONE\n\twep_key0=«wep»\n\twep_key1=\"«rnd:alnum=13»\"\n\twep_tx_keyidx=0\n}\n"),
       ("`password`: EAP 비밀번호", [EAP + "\teap=PEAP\n\tidentity=\"‹user›\"\n\tpassword=\"«pw»\"\n\tphase2=\"auth=MSCHAPV2\"\n}\n", EAP + "\teap=PEAP\n\tidentity=\"‹user›\"\n\tpassword=hash:«hash:ntlm»\n}\n"]),
       ("`private_key_passwd`", EAP + "\teap=TLS\n\tidentity=\"‹user›@‹domain›\"\n\tclient_cert=\"/etc/cert/user.pem\"\n\tprivate_key=\"/etc/cert/user.prv\"\n\tprivate_key_passwd=\"«pw»\"\n}\n"),
       ("`private_key2_passwd`", EAP + "\teap=PEAP\n\tidentity=\"‹user›\"\n\tphase2=\"autheap=TLS\"\n\tprivate_key2=\"/etc/cert/user2.prv\"\n\tprivate_key2_passwd=\"«pw»\"\n}\n"),
       ("`pin`: 스마트카드/엔진 PIN", EAP + "\teap=TLS\n\tidentity=\"‹user›\"\n\tengine=1\n\tengine_id=\"pkcs11\"\n\tkey_id=\"45\"\n\tpin=\"«pin»\"\n}\n"),
       ("`mka_cak`: MACsec CAK", "network={\n\tkey_mgmt=NONE\n\teapol_flags=0\n\tmacsec_policy=1\n\tmka_cak=«mkacak»\n\tmka_ckn=«id:keyid»\n}\n"),
       ("`private_key`: 개인키 파일 경로", EAP + "\teap=TLS\n\tidentity=\"‹user›\"\n\tprivate_key=\"«path=/etc/cert/user.prv;/etc/wpa_supplicant/‹user›.key;pkcs11:object=wifi-key»\"\n}\n"),
       ("`ext_password_backend`", "ext_password_backend=test:pw0=«pw»|pw1=«pw»\n\nnetwork={\n\tssid=\"‹org›\"\n\tpsk=«ref=ext:pw0;ext:pw1»\n}\n")]))

add(S("`id_rsa`, `id_ed25519`", F("pem", ["home/{user}/.ssh/id_ed25519", "home/{user}/.ssh/id_rsa", "root/.ssh/{app}_deploy"]),
      [("`-----BEGIN OPENSSH PRIVATE KEY-----`", ["«pem:openssh»\n", "«pem:opensshenc»\n"]),
       ("`-----BEGIN RSA PRIVATE KEY-----`", ["«pem:rsa»\n", "«pem:rsaenc»\n"])],))
SECTIONS[-1]["forms"] = [F("pem", ["home/{user}/.ssh/id_ed25519", "root/.ssh/{app}_deploy", "home/{user}/.ssh/{app}_ed25519"])]
SECTIONS[-1]["items"][1] = ("`-----BEGIN RSA PRIVATE KEY-----`", ["«pem:rsa»\n", "«pem:rsaenc»\n"],
                            [F("pem", ["home/{user}/.ssh/id_rsa", "root/.ssh/id_rsa", "home/{user}/.ssh/{app}_rsa"])])

PEMF = F("pem", ["etc/ssl/private/{app}.key", "certs/{env}/server.pem", "secrets/{app}-tls.key"])
add(S("`*.pem`, `*.key`", PEMF,
      [("`-----BEGIN PRIVATE KEY-----`", "«pem:pkcs8»\n"), ("`-----BEGIN ENCRYPTED PRIVATE KEY-", "«pem:enc»\n"),
       ("`-----BEGIN RSA PRIVATE KEY-----`", ["«pem:rsa»\n", "«pubcert»\n«pem:rsa»\n"]), ("`-----BEGIN EC PRIVATE KEY-----`", "-----BEGIN EC PARAMETERS-----\nBggqhkjOPQMBBw==\n-----END EC PARAMETERS-----\n«pem:ec»\n"),
       ("`-----BEGIN DSA PRIVATE KEY-----`", "«pem:dsa»\n")]))

P12H = "MAC: sha256, Iteration 2048\nMAC length: 32, salt length: 8\n"
P12 = F("openssl-dump", ["dumps/{app}-pkcs12-info.txt", "certs/{app}.p12.info.txt"])
add(S("`*.p12`, `*.pfx` (바이너리, ASN.1 DER)", P12,
      [("`keyBag`: 평문 PKCS#8 개인키", P12H + "PKCS7 Data\nKey bag\nBag Attributes\n    localKeyID: 01 00 00 00\n    friendlyName: ‹app›\nKey Attributes: <No Attributes>\n«pem:pkcs8»\n"),
       ("`pkcs8ShroudedKeyBag`", P12H + "PKCS7 Data\nShrouded Keybag: PBES2, PBKDF2, AES-256-CBC, Iteration 2048, PRF hmacWithSHA256\nBag Attributes\n    friendlyName: ‹app›\nKey Attributes: <No Attributes>\n«pem:enc»\n"),
       ("`secretBag`: 임의 비밀", P12H + "PKCS7 Data\nSecret bag\nBag Attributes\n    friendlyName: ‹app›-aes\nBag Type: 1.2.840.113549.1.12.10.1.5\nBag Value: «hex64»\n"),
       ("`certBag`, `crlBag`", P12H + "PKCS7 Encrypted data: PBES2, PBKDF2, AES-256-CBC, Iteration 2048, PRF hmacWithSHA256\nCertificate bag\nBag Attributes\n    friendlyName: ‹app›\n"
                               "subject=CN = ‹fqdn›\nissuer=CN = ‹org› Issuing CA\n«pubcert»\n"),
       ("무결성/암호화 비밀번호는 파일 밖에서 입력", "#!/bin/sh\nset -e\nopenssl pkcs12 -export -in certs/‹app›.crt -inkey certs/‹app›.key -name ‹app› \\\n  -out certs/‹app›.p12 -passout pass:«pw»\n",
        [F("shell", ["scripts/make-p12.sh", "bin/export-{app}-p12.sh"])])]))

KT = F("text", ["dumps/{app}-keystore-list.txt", "certs/{app}.jks.list.txt"])
KTS = F("shell", ["scripts/keystore.sh", "bin/{app}-keystore.sh"])
add(S("`*.jks` (바이너리)", KT,
      [("`PrivateKeyEntry`", "Keystore type: JKS\nKeystore provider: SUN\n\nYour keystore contains 1 entry\n\nAlias name: «id=‹app›;‹app›-tls»\nCreation date: Nov 26, 2026\nEntry type: «set=PrivateKeyEntry»\n"
                             "Certificate chain length: 2\nCertificate[1]:\nOwner: CN=‹fqdn›, O=‹org›\nIssuer: CN=‹org› Issuing CA\nCertificate fingerprints:\n\t SHA256: «id:fingerprint»\n"),
       ("`SecretKeyEntry`: JKS는 미지원", "#!/bin/sh\n# JKS refuses secret keys (\"Cannot store non-PrivateKeys\"); use PKCS12\nkeytool -genseckey -alias ‹app›-aes -keyalg AES -keysize 256 \\\n"
                                         "  -keystore ‹app›.p12 -storetype PKCS12 -storepass «pw»\n", [KTS]),
       ("`-storepass`: 키스토어 비밀번호", "#!/bin/sh\nkeytool -genkeypair -alias ‹app› -keyalg RSA -keysize 2048 -validity 365 \\\n  -keystore ‹app›.jks -storepass «pw» -dname \"CN=‹fqdn›, O=‹org›\"\n", [KTS]),
       ("`-keypass`: 엔트리 키 비밀번호", "#!/bin/sh\nkeytool -importkeystore -srckeystore ‹app›.p12 -srcstoretype PKCS12 -destkeystore ‹app›.jks \\\n  -deststorepass «pw» -destkeypass «pw» -srcstorepass «pw»\n", [KTS]),
       ("`trustedCertEntry`", "Keystore type: JKS\nKeystore provider: SUN\n\nYour keystore contains 1 entry\n\n‹org›-root-ca, Nov 26, 2026, «set=trustedCertEntry»,\nCertificate fingerprint (SHA-256): «id:fingerprint»\n")]))

SD = F("systemd", ["etc/systemd/system/{app}.service", "lib/systemd/system/{app}-worker.service"],
       head=["[Unit]\nDescription=‹app› service\nAfter=network-online.target\n\n[Service]\nUser=‹user›\n", "[Unit]\nDescription=‹app› worker\n\n[Service]\nType=simple\n"],
       tail="\n[Install]\nWantedBy=multi-user.target\n")
add(S("systemd 유닛 파일", SD,
      [("`Environment=`", ["Environment=\"DB_PASSWORD=«pw»\" \"‹VAR›=«secret»\"\nExecStart=/opt/‹app›/bin/server\n", "Environment=API_TOKEN=«token»\nExecStart=/opt/‹app›/bin/worker\n"]),
       ("`EnvironmentFile=`", "EnvironmentFile=-«path:env»\nExecStart=/opt/‹app›/bin/server\n"),
       ("`LoadCredential=`", "LoadCredential=db-password:«path=/etc/‹app›/db-password;/run/secrets/‹app›»\nExecStart=/opt/‹app›/bin/server\n"),
       ("`LoadCredentialEncrypted=`", "LoadCredentialEncrypted=tls-key:«path=/etc/credstore.encrypted/‹app›.cred;/var/lib/‹app›/tls.cred»\nExecStart=/opt/‹app›/bin/server\n"),
       ("`SetCredential=`", "SetCredential=api-token:«token»\nExecStart=/opt/‹app›/bin/server\n"),
       ("`SetCredentialEncrypted=`", "SetCredentialEncrypted=db-password: \\\n        «enc:systemd»\nExecStart=/opt/‹app›/bin/server\n"),
       ("`ExecStart=` 인자", ["ExecStart=/usr/local/bin/‹app› --db-password=«pw» --listen :8080\n", "ExecStart=/opt/‹app›/bin/agent --api-key «apikey» --region ‹region›\n"])]))

add(S("`crontab`", F("crontab", ["var/spool/cron/crontabs/{user}", "etc/cron.d/{app}"]),
      [("고정 key 없음. `NAME=value`", ["SHELL=/bin/bash\nMAILTO=ops@‹domain›\nAWS_SECRET_ACCESS_KEY=«awssk»\n0 3 * * * /usr/local/bin/backup.sh --password «pw» >> /var/log/backup.log 2>&1\n",
                                        "PATH=/usr/local/bin:/usr/bin:/bin\n*/15 * * * * curl -fsS -H \"Authorization: Bearer «token»\" https://hc.‹domain›/ping/‹app›\n"])]))

SUP = F("ini", ["etc/supervisor/supervisord.conf", "etc/supervisord.d/{app}.ini"], head=["[supervisord]\nnodaemon=false\n\n", ""])
add(S("`supervisord.conf`", SUP,
      [("`[unix_http_server] password`", "[unix_http_server]\nfile=/var/run/supervisor.sock\nchmod=0700\nusername=‹user›\npassword=«pw¦hash:supervisor»\n"),
       ("`[inet_http_server] password`", "[inet_http_server]\nport=127.0.0.1:9001\nusername=‹user›\npassword=«hash:supervisor¦pw»\n"),
       ("`[supervisorctl] password`", "[supervisorctl]\nserverurl=unix:///var/run/supervisor.sock\nusername=‹user›\npassword=«pw»\n"),
       ("`[program:x] environment=`", "[program:‹app›]\ncommand=/opt/‹app›/bin/server\nenvironment=DB_PASSWORD=\"«pw»\",‹VAR›=\"«secret»\",LOG_LEVEL=\"info\"\n"),
       ("`[supervisord] environment=`", "[supervisorctl]\nserverurl=unix:///var/run/supervisor.sock\n\n[supervisord]\nlogfile=/var/log/supervisord.log\nenvironment=API_TOKEN=\"«token»\",HOME=\"/home/‹user›\"\n",
        [F("ini", ["etc/supervisor/supervisord.conf", "etc/supervisord.conf"])])]))

add(S("`sasl_passwd` (Postfix)", F("postmap", ["etc/postfix/sasl_passwd", "etc/postfix/sasl/sasl_passwd"]),
      [("`[host]:port user:password`", ["[smtp.‹domain›]:587 ‹user›@‹domain›:«pw»\n", "[email-smtp.‹region›.amazonaws.com]:587 «akid»:«sespw»\n"])]))

MS = F("msmtp", ["home/{user}/.msmtprc", "etc/msmtprc"], head="defaults\nauth on\ntls on\ntls_trust_file /etc/ssl/certs/ca-certificates.crt\nlogfile ~/.msmtp.log\n\n")
add(S("`.msmtprc`", MS,
      [("`password`: SMTP 비밀번호", "account ‹app›\nhost smtp.‹domain›\nport 587\nfrom ‹email›\nuser ‹user›\npassword «pw»\n"),
       ("`passwordeval`", "account ‹app›\nhost smtp.‹domain›\nuser ‹user›\npasswordeval \"«cmd=gpg --quiet --for-your-eyes-only --no-tty --decrypt ~/.msmtp-password.gpg¦cmd=pass show mail/‹app›¦cmd=secret-tool lookup service msmtp account ‹app›»\"\n"),
       ("`tls_key_file`", "account ‹app›\nhost smtp.‹domain›\ntls_cert_file /home/‹user›/.certs/mail.crt\ntls_key_file «path:key»\n")]))

FM = F("fetchmail", ["home/{user}/.fetchmailrc", "root/.fetchmailrc"], head=["set daemon 300\nset logfile ~/.fetchmail.log\n\n", ""])
add(S("`.fetchmailrc`", FM,
      [("`password`: 메일 계정 비밀번호", "poll imap.‹domain› protocol IMAP\n  user \"‹user›\" there with password \"«pw»\" is \"‹user›\" here\n  ssl\n"),
       ("`sslkey`", "poll imap.‹domain› protocol IMAP\n  user \"‹user›\" is \"‹user›\" here\n  ssl\n  sslcert /home/‹user›/.certs/mail.crt\n  sslkey «path:key»\n")]))

FS = F("fstab", ["etc/fstab"], head=["UUID=3f1c2a9e-1b7d-4c2e-9a51-0d4f7b9e2c11 / ext4 defaults 0 1\n", "# <file system> <mount point> <type> <options> <dump> <pass>\n"])
NAS = "//nas.‹domain›/‹app› /mnt/‹app› cifs "
add(S("`/etc/fstab` (cifs)", FS,
      [("`password=` (별칭 `pass=`)", [NAS + "username=‹user›,password=«pw»,uid=1000,iocharset=utf8 0 0\n", NAS + "user=‹user›,pass=«pw»,vers=3.0 0 0\n"]),
       ("`password2=` (별칭 `pass2=`)", [NAS + "username=‹user›,password=«pw»,password2=«pw»,vers=3.1.1 0 0\n", NAS + "user=‹user›,pass=«pw»,pass2=«pw» 0 0\n"]),
       ("`credentials=` (별칭 `cred=`)", [NAS + "credentials=«path=/root/.smbcredentials;/etc/samba/‹app›.cred»,uid=1000 0 0\n", NAS + "cred=«path=/etc/samba/creds/‹app›»,vers=3.0 0 0\n"]),
       ("`username=` (별칭 `user=`), `domain=`", [NAS + "username=«user»,domain=«set=‹ORG›;WORKGROUP»,credentials=/root/.smbcredentials 0 0\n", NAS + "user=«user»,dom=«set=‹ORG›;WORKGROUP»,cred=/root/.smb 0 0\n"])]))

SMB = F("ini", ["root/.smbcredentials", "etc/samba/{app}.cred", "home/{user}/.smbcredentials"])
add(S("Samba/CIFS credentials 파일", SMB,
      [("`password=`: 비밀번호", "username=‹user›\npassword=«pw»\ndomain=‹ORG›\n"),
       ("`username=`, `domain=`", "username=«user»\ndomain=«set=‹ORG›;WORKGROUP»\n")]))
