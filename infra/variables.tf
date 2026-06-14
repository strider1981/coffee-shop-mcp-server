variable "aws_region" {
  description = "AWS region to deploy into."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Name prefix for created resources."
  type        = string
  default     = "coffee-shop-mcp"
}

variable "orders_bucket_name" {
  description = "S3 bucket name for orders.json. Must be globally unique. Leave empty to auto-generate."
  type        = string
  default     = ""
}

variable "orders_key" {
  description = "S3 object key for the orders JSON array."
  type        = string
  default     = "orders.json"
}

variable "lambda_memory_mb" {
  description = "Lambda memory size in MB (also scales CPU)."
  type        = number
  default     = 1024
}

variable "lambda_timeout_s" {
  description = "Lambda timeout in seconds."
  type        = number
  default     = 30
}

variable "lambda_web_adapter_layer_arn" {
  description = "ARN of the AWS Lambda Web Adapter layer for the region/arch. Update the version as needed."
  type        = string
  default     = "arn:aws:lambda:us-east-1:753240598075:layer:LambdaAdapterLayerX86:25"
}

variable "build_dir" {
  description = "Path to the packaged Lambda build directory (produced by `make build`)."
  type        = string
  default     = "../build"
}
