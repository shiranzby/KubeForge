{{/*
Expand the name of the chart.
*/}}
{{- define "kube-forge.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "kube-forge.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{/*
Selector labels for the primary Go backend (preserved as app: kubeforge-go).
*/}}
{{- define "kube-forge.selectorLabels" -}}
app: kubeforge-go
{{- end -}}

{{/*
Common labels shared across chart resources.
*/}}
{{- define "kube-forge.labels" -}}
{{ include "kube-forge.selectorLabels" . }}
app.kubernetes.io/name: {{ include "kube-forge.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | quote }}
app.kubernetes.io/part-of: kube-forge-lab
{{- end -}}

{{/*
ServiceAccount name helper.
*/}}
{{- define "kube-forge.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (printf "%s-sa" (include "kube-forge.fullname" .)) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}
