{{- define "hoveriq.name" -}}{{ .Release.Name }}{{- end -}}
{{- define "hoveriq.secretName" -}}{{ .Values.secrets.existingSecret | default (printf "%s-secrets" .Release.Name) }}{{- end -}}
{{- define "hoveriq.labels" -}}
app.kubernetes.io/name: hoveriq
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}
{{- define "hoveriq.image" -}}{{ .Values.image.repository }}:{{ .Values.image.tag }}{{- end -}}

{{/* Environment shared by every app container */}}
{{- define "hoveriq.env" -}}
- name: POSTGRES_HOST
  value: {{ if .Values.postgres.enabled }}{{ .Release.Name }}-postgres{{ else }}""{{ end }}
- name: POSTGRES_DB
  value: {{ .Values.postgres.database | quote }}
- name: POSTGRES_USER
  value: {{ .Values.postgres.user | quote }}
- name: JOB_MODE
  value: worker
- name: AUTO_CREATE_TABLES
  value: "false"
- name: AUTO_SEED
  value: "false"
- name: MEDIA_ROOT
  value: /data/media
- name: PRIVATE_ROOT
  value: /data/private
{{- end -}}

{{- define "hoveriq.envFrom" -}}
- configMapRef:
    name: {{ .Release.Name }}-config
- secretRef:
    name: {{ include "hoveriq.secretName" . }}
{{- end -}}

{{- define "hoveriq.filesVolume" -}}
- name: files
  persistentVolumeClaim:
    claimName: {{ .Release.Name }}-files
{{- end -}}
