output "vpc_id" {
  value = aws_vpc.nexus_vpc.id
}

output "forensic_bucket_name" {
  value = aws_s3_bucket.forensic_images.bucket
}

output "rds_endpoint" {
  value = aws_db_instance.nexus_postgres.endpoint
}
