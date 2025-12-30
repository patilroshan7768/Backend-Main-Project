console.log("✅ aiRoutes.js loaded");

const express = require("express");
const router = express.Router();
const multer = require("multer");

const { authenticate } = require("../middlewares/auth");
const {
  summarize,
  generateQuiz,
  transcribe,
} = require("../controllers/aiController");

// Multer config for audio uploads
const upload = multer({ dest: "uploads/" });

/**
 * @swagger
 * /api/ai/summarize:
 *   post:
 *     summary: Summarize text using AI (BART / T5)
 *     tags: [AI]
 *     security:
 *       - bearerAuth: []
 *     requestBody:
 *       required: true
 *       content:
 *         application/json:
 *           schema:
 *             type: object
 *             properties:
 *               text:
 *                 type: string
 *                 description: Text to summarize
 *                 example: "Artificial Intelligence enables personalized learning experiences."
 *     responses:
 *       200:
 *         description: Successfully summarized text
 */

router.get("/test", (req, res) => {
  res.json({ success: true, message: "AI route test working" });
});


router.post(
  "/summarize",
  authenticate,
  summarize
);

/**
 * @swagger
 * /api/ai/quiz:
 *   post:
 *     summary: Generate quiz questions from text using AI
 *     tags: [AI]
 *     security:
 *       - bearerAuth: []
 *     requestBody:
 *       required: true
 *       content:
 *         application/json:
 *           schema:
 *             type: object
 *             properties:
 *               text:
 *                 type: string
 *                 description: Input text for quiz generation
 *                 example: "Artificial Intelligence in education"
 *     responses:
 *       200:
 *         description: Successfully generated quiz
 */
router.post(
  "/quiz",
  authenticate,
  generateQuiz
);

/**
 * @swagger
 * /api/ai/transcribe:
 *   post:
 *     summary: Transcribe audio file using Whisper AI
 *     tags: [AI]
 *     security:
 *       - bearerAuth: []
 *     requestBody:
 *       required: true
 *       content:
 *         multipart/form-data:
 *           schema:
 *             type: object
 *             properties:
 *               file:
 *                 type: string
 *                 format: binary
 *                 description: Audio file to be transcribed
 *     responses:
 *       200:
 *         description: Successfully transcribed audio
 */
router.post(
  "/transcribe",
  authenticate,
  upload.single("file"),
  transcribe
);

module.exports = router;
