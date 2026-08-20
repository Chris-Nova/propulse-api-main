# SSH Access to EC2 Instance

### First Time Setup
Before connecting to the EC2 instance for the first time, you need to set the correct permissions on the SSH key file:

```bash
chmod 600 main-key.pem
```

This command sets the proper permissions (read/write for owner only) that SSH requires for security.

### Connecting to EC2 Instance
Use the following command to SSH into the EC2 instance:

```bash
ssh -i main-key.pem ubuntu@ec2-3-149-61-104.us-east-2.compute.amazonaws.com
```

This command connects to the EC2 instance using the `main-key.pem` private key file with the `ubuntu` user.


#there should be mails for initiating, success/failure for billing
#put endpoint to upgrade/downgrade plan

