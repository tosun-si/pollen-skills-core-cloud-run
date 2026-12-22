variable "REGISTRY" {
  default = ""
}

variable "CACHE_REGISTRY" {
  default = ""
}

variable "IMAGE_NAME" {
  default = "worldcup-mcp"
}

variable "TAG" {
  default = "local"
}

group "default" {
  targets = ["app"]
}

target "app" {
  context    = "."
  dockerfile = "Dockerfile"
  platforms  = ["linux/amd64"]
  tags = [
    REGISTRY != "" ? "${REGISTRY}/${IMAGE_NAME}:${TAG}" : "${IMAGE_NAME}:${TAG}",
  ]
  # ignore-error=true lets a missing/inaccessible cache image fall back to a
  # cold build instead of failing the whole bake (first build / local dev).
  cache-from = CACHE_REGISTRY != "" ? [
    "type=registry,ref=${CACHE_REGISTRY}/${IMAGE_NAME}:buildcache,ignore-error=true",
  ] : []
  cache-to = CACHE_REGISTRY != "" ? [
    "type=registry,ref=${CACHE_REGISTRY}/${IMAGE_NAME}:buildcache,mode=max",
  ] : []
}
