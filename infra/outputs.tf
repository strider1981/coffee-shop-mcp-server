output "mcp_endpoint" {
  description = "Streamable HTTP MCP endpoint URL."
  value       = "${aws_apigatewayv2_api.mcp.api_endpoint}/mcp"
}

output "orders_bucket" {
  description = "S3 bucket holding orders.json."
  value       = aws_s3_bucket.orders.id
}

output "lambda_function_name" {
  description = "Deployed Lambda function name."
  value       = aws_lambda_function.mcp.function_name
}
