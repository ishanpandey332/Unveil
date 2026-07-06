import prisma from '../config/prisma';

interface SaveScanParams {
  userId: string;
  type: string;
  inputPreview: string;
  result: any;
  confidence: number;
}

async function saveScan({
  userId,
  type,
  inputPreview,
  result,
  confidence
}: SaveScanParams): Promise<void> {
  try {
    await prisma.scan.create({
      data: {
        user_id: userId,
        type,
        input_preview: inputPreview,
        result,
        confidence: confidence / 100
      }
    });
  } catch (err: any) {
    console.error('Database save error:', err.message);
  }
}

export default saveScan;
