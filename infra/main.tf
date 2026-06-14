terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}

locals {
  orders_bucket_name = var.orders_bucket_name != "" ? var.orders_bucket_name : "${var.project_name}-orders-${data.aws_caller_identity.current.account_id}"
}

# ---------------------------------------------------------------------------
# Packaging: zip the build directory produced by `make build`.
# ---------------------------------------------------------------------------
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = var.build_dir
  output_path = "${path.module}/lambda_package.zip"
}

# ---------------------------------------------------------------------------
# Orders bucket
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "orders" {
  bucket = local.orders_bucket_name
}

resource "aws_s3_bucket_versioning" "orders" {
  bucket = aws_s3_bucket.orders.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_public_access_block" "orders" {
  bucket                  = aws_s3_bucket.orders.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ---------------------------------------------------------------------------
# IAM
# ---------------------------------------------------------------------------
data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  name               = "${var.project_name}-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "logs" {
  role       = aws_iam_role.lambda.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

data "aws_iam_policy_document" "orders_access" {
  statement {
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["${aws_s3_bucket.orders.arn}/${var.orders_key}"]
  }

  # ListBucket is required so a missing orders.json returns 404 NoSuchKey
  # (handled as "no orders yet") rather than 403 AccessDenied.
  statement {
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.orders.arn]
    condition {
      test     = "StringEquals"
      variable = "s3:prefix"
      values   = [var.orders_key]
    }
  }
}

resource "aws_iam_role_policy" "orders_access" {
  name   = "${var.project_name}-orders-access"
  role   = aws_iam_role.lambda.id
  policy = data.aws_iam_policy_document.orders_access.json
}

# ---------------------------------------------------------------------------
# Lambda function (Lambda Web Adapter runs the FastMCP HTTP app)
# ---------------------------------------------------------------------------
resource "aws_lambda_function" "mcp" {
  function_name    = var.project_name
  role             = aws_iam_role.lambda.arn
  runtime          = "python3.13"
  handler          = "run.sh"
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  memory_size      = var.lambda_memory_mb
  timeout          = var.lambda_timeout_s
  layers           = [var.lambda_web_adapter_layer_arn]

  environment {
    variables = {
      AWS_LAMBDA_EXEC_WRAPPER = "/opt/bootstrap"
      PORT                    = "8080"
      ORDERS_BUCKET           = aws_s3_bucket.orders.id
      ORDERS_KEY              = var.orders_key
    }
  }
}

# ---------------------------------------------------------------------------
# API Gateway (HTTP API) -> Lambda
# ---------------------------------------------------------------------------
resource "aws_apigatewayv2_api" "mcp" {
  name          = "${var.project_name}-api"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "mcp" {
  api_id                 = aws_apigatewayv2_api.mcp.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.mcp.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "mcp" {
  api_id    = aws_apigatewayv2_api.mcp.id
  route_key = "ANY /mcp"
  target    = "integrations/${aws_apigatewayv2_integration.mcp.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.mcp.id
  name        = "$default"
  auto_deploy = true
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.mcp.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.mcp.execution_arn}/*/*"
}
