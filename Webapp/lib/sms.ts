import { SNSClient, PublishCommand } from "@aws-sdk/client-sns";

let client: SNSClient | null = null;

function getClient(): SNSClient {
  if (client !== null) {
    return client;
  }

  const region = process.env.AWS_SNS_REGION ?? process.env.AWS_REGION;
  if (!region) {
    throw new Error(
      "AWS_SNS_REGION (or AWS_REGION) must be set in the environment"
    );
  }

  client = new SNSClient({ region });
  return client;
}

export function buildVerificationMessage(code: string): string {
  return `Hey — here's your code for Parashell: ${code} \n If you did not request a signup code ignore this text.`;
}

export async function sendVerificationSms(
  toE164: string,
  code: string
): Promise<void> {
  const senderId = process.env.AWS_SNS_SENDER_ID;

  await getClient().send(
    new PublishCommand({
      PhoneNumber: toE164,
      Message: buildVerificationMessage(code),
      MessageAttributes: {
        "AWS.SNS.SMS.SMSType": {
          DataType: "String",
          StringValue: "Transactional",
        },
        ...(senderId
          ? {
              "AWS.SNS.SMS.SenderID": {
                DataType: "String",
                StringValue: senderId,
              },
            }
          : {}),
      },
    })
  );
}
