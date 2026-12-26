"""
M10 Firestore Security Rules Test (Firebase Emulator)
Tests: exams, examResults collections with new M10 fields

Run with: firebase emulator:start --only firestore
Then: npm run test:rules:m10 (or mocha firestore.rules.m10.test.js)
"""

const assert = require("assert");
const { initializeTestEnvironment, assertFails, assertSucceeds } = require("@firebase/rules-unit-testing");
const fs = require("fs");

let testEnv;

before(async () => {
    // Load Firestore rules
    const rulesContent = fs.readFileSync(__dirname + "/../firestore.rules", "utf8");
    
    testEnv = await initializeTestEnvironment({
        projectId: "officeomr-test",
        firestore: {
            rules: rulesContent,
            port: 8080
        }
    });
});

after(async () => {
    await testEnv.cleanup();
});

describe("M10 Firestore Rules - exams/{examId}", () => {
    
    it("teacher can read their own exam", async () => {
        const db = testEnv.authenticatedContext("teacher@school.com", {
            role: "teacher",
            email: "teacher@school.com",
            orgId: "org123"
        }).firestore();
        
        // Set allowedUsers doc for teacher
        const allowedUsersDb = testEnv.adminContext().firestore();
        await allowedUsersDb.collection("allowedUsers").doc("teacher@school.com").set({
            email: "teacher@school.com",
            active: true,
            orgId: "org123",
            dailyQuota: 100
        });
        
        // Create exam with ownerUid matching token
        await allowedUsersDb.collection("exams").doc("exam001").set({
            ownerUid: "teacher@school.com",
            subject: "数学",
            grade: "高二A",
            questionCount: 100,
            createdAt: new Date()
        });
        
        // Teacher should be able to read
        await assertSucceeds(
            db.collection("exams").doc("exam001").get()
        );
    });
    
    it("teacher cannot read others' exams", async () => {
        const db = testEnv.authenticatedContext("teacher2@school.com", {
            role: "teacher",
            email: "teacher2@school.com",
            orgId: "org123"
        }).firestore();
        
        // Should fail - ownerUid doesn't match
        await assertFails(
            db.collection("exams").doc("exam001").get()
        );
    });
    
    it("teacher cannot create exam directly (admin-only via Cloud Functions)", async () => {
        const db = testEnv.authenticatedContext("teacher@school.com", {
            role: "teacher",
            email: "teacher@school.com",
            orgId: "org123"
        }).firestore();
        
        await assertFails(
            db.collection("exams").doc("exam002").set({
                ownerUid: "teacher@school.com",
                questionCount: 50
            })
        );
    });
    
    it("unauthenticated user cannot read exams", async () => {
        const db = testEnv.unauthenticatedContext().firestore();
        
        await assertFails(
            db.collection("exams").doc("exam001").get()
        );
    });
});

describe("M10 Firestore Rules - examResults/{examId}_{studentId}", () => {
    
    beforeEach(async () => {
        const admin = testEnv.adminContext().firestore();
        
        // Create teacher1 in allowedUsers
        await admin.collection("allowedUsers").doc("teacher1@school.com").set({
            email: "teacher1@school.com",
            active: true,
            orgId: "org123"
        });
        
        // Create teacher2 in allowedUsers
        await admin.collection("allowedUsers").doc("teacher2@school.com").set({
            email: "teacher2@school.com",
            active: true,
            orgId: "org123"
        });
        
        // Create exam and result
        await admin.collection("exams").doc("exam001").set({
            ownerUid: "teacher1@school.com",
            subject: "数学"
        });
        
        await admin.collection("examResults").doc("exam001_S001").set({
            examId: "exam001",
            studentId: "S001",
            ownerUid: "teacher1@school.com",
            gradedByUid: "teacher1@school.com",
            batchId: "batch-123",
            batchLabel: "高二A班",
            scanSeq: 0,
            gradeStatus: "graded",
            correctCount: 85,
            totalCount: 100,
            recognizedAnswers: { 0: "A", 1: "B" },
            createdAt: new Date()
        });
    });
    
    it("owner can read their own examResults", async () => {
        const db = testEnv.authenticatedContext("teacher1@school.com", {
            role: "teacher",
            email: "teacher1@school.com",
            orgId: "org123"
        }).firestore();
        
        await assertSucceeds(
            db.collection("examResults").doc("exam001_S001").get()
        );
    });
    
    it("other teacher cannot read examResults they don't own", async () => {
        const db = testEnv.authenticatedContext("teacher2@school.com", {
            role: "teacher",
            email: "teacher2@school.com",
            orgId: "org123"
        }).firestore();
        
        await assertFails(
            db.collection("examResults").doc("exam001_S001").get()
        );
    });
    
    it("grader can read examResults if gradedByUid matches", async () => {
        const admin = testEnv.adminContext().firestore();
        
        // Create a result graded by teacher2
        await admin.collection("examResults").doc("exam001_S002").set({
            examId: "exam001",
            studentId: "S002",
            ownerUid: "teacher1@school.com",
            gradedByUid: "teacher2@school.com",  // graded by teacher2
            batchId: "batch-123",
            scanSeq: 1,
            gradeStatus: "graded",
            correctCount: 90
        });
        
        const db = testEnv.authenticatedContext("teacher2@school.com", {
            role: "teacher",
            email: "teacher2@school.com",
            orgId: "org123"
        }).firestore();
        
        // teacher2 should be able to read (matches gradedByUid)
        await assertSucceeds(
            db.collection("examResults").doc("exam001_S002").get()
        );
    });
    
    it("teacher cannot create examResults directly", async () => {
        const db = testEnv.authenticatedContext("teacher1@school.com", {
            role: "teacher",
            email: "teacher1@school.com",
            orgId: "org123"
        }).firestore();
        
        await assertFails(
            db.collection("examResults").doc("exam001_S003").set({
                examId: "exam001",
                studentId: "S003",
                ownerUid: "teacher1@school.com",
                gradeStatus: "graded"
            })
        );
    });
    
    it("unauthenticated user cannot read examResults", async () => {
        const db = testEnv.unauthenticatedContext().firestore();
        
        await assertFails(
            db.collection("examResults").doc("exam001_S001").get()
        );
    });
    
    it("inactive teacher cannot read examResults", async () => {
        const admin = testEnv.adminContext().firestore();
        
        // Set teacher1 as inactive
        await admin.collection("allowedUsers").doc("teacher1@school.com").update({
            active: false
        });
        
        const db = testEnv.authenticatedContext("teacher1@school.com", {
            role: "teacher",
            email: "teacher1@school.com",
            orgId: "org123"
        }).firestore();
        
        await assertFails(
            db.collection("examResults").doc("exam001_S001").get()
        );
    });
});

describe("M10 Firestore Rules - New Fields (M10 specific)", () => {
    
    beforeEach(async () => {
        const admin = testEnv.adminContext().firestore();
        
        await admin.collection("allowedUsers").doc("teacher@school.com").set({
            email: "teacher@school.com",
            active: true,
            orgId: "org123"
        });
        
        await admin.collection("exams").doc("exam002").set({
            ownerUid: "teacher@school.com",
            subject: "英语",
            grade: "高一B"
        });
    });
    
    it("examResults with M10 fields (batchLabel, gradeStatus) are readable", async () => {
        const admin = testEnv.adminContext().firestore();
        const teacher = testEnv.authenticatedContext("teacher@school.com", {
            role: "teacher",
            email: "teacher@school.com",
            orgId: "org123"
        }).firestore();
        
        // Admin creates result with all M10 fields
        await admin.collection("examResults").doc("exam002_S100").set({
            examId: "exam002",
            studentId: "S100",
            ownerUid: "teacher@school.com",
            gradedByUid: "teacher@school.com",
            batchId: "batch-456",
            batchLabel: "英语模拟考 2026-11-19",
            scanSeq: 2,
            gradeStatus: "pending_review",
            reviewItems: [5, 10, 15],
            correctCount: 72,
            totalCount: 100
        });
        
        // Teacher should be able to read all fields
        const result = await teacher.collection("examResults").doc("exam002_S100").get();
        assert.strictEqual(result.data().batchLabel, "英语模拟考 2026-11-19");
        assert.strictEqual(result.data().gradeStatus, "pending_review");
        assert.deepStrictEqual(result.data().reviewItems, [5, 10, 15]);
    });
    
    it("examResults with gradeStatus=needs_id are readable", async () => {
        const admin = testEnv.adminContext().firestore();
        const teacher = testEnv.authenticatedContext("teacher@school.com", {
            role: "teacher",
            email: "teacher@school.com",
            orgId: "org123"
        }).firestore();
        
        await admin.collection("examResults").doc("exam002_TEMP001").set({
            examId: "exam002",
            studentId: "",  // Empty for needs_id
            ownerUid: "teacher@school.com",
            gradeStatus: "needs_id"
        });
        
        const result = await teacher.collection("examResults").doc("exam002_TEMP001").get();
        assert.strictEqual(result.data().gradeStatus, "needs_id");
    });
    
    it("examResults with gradeStatus=conflict are readable", async () => {
        const admin = testEnv.adminContext().firestore();
        const teacher = testEnv.authenticatedContext("teacher@school.com", {
            role: "teacher",
            email: "teacher@school.com",
            orgId: "org123"
        }).firestore();
        
        await admin.collection("examResults").doc("exam002_S200").set({
            examId: "exam002",
            studentId: "S200",
            ownerUid: "teacher@school.com",
            gradeStatus: "conflict",
            batchId: "batch-789"
        });
        
        const result = await teacher.collection("examResults").doc("exam002_S200").get();
        assert.strictEqual(result.data().gradeStatus, "conflict");
    });
    
    it("examResults with teacherOverrides are readable", async () => {
        const admin = testEnv.adminContext().firestore();
        const teacher = testEnv.authenticatedContext("teacher@school.com", {
            role: "teacher",
            email: "teacher@school.com",
            orgId: "org123"
        }).firestore();
        
        await admin.collection("examResults").doc("exam002_S300").set({
            examId: "exam002",
            studentId: "S300",
            ownerUid: "teacher@school.com",
            gradeStatus: "graded",
            teacherOverrides: [
                {
                    questionId: 5,
                    newAnswer: "B",
                    originalAnswer: "A",
                    timestamp: new Date(),
                    overriddenBy: "teacher@school.com"
                }
            ]
        });
        
        const result = await teacher.collection("examResults").doc("exam002_S300").get();
        assert.strictEqual(result.data().teacherOverrides.length, 1);
        assert.strictEqual(result.data().teacherOverrides[0].questionId, 5);
    });
});

describe("M10 Firestore Rules - Consistency Checks", () => {
    
    it("both owner and grader can read when both are set", async () => {
        const admin = testEnv.adminContext().firestore();
        
        // Set up two teachers
        await admin.collection("allowedUsers").doc("owner@school.com").set({
            email: "owner@school.com",
            active: true,
            orgId: "org123"
        });
        
        await admin.collection("allowedUsers").doc("grader@school.com").set({
            email: "grader@school.com",
            active: true,
            orgId: "org123"
        });
        
        // Create exam
        await admin.collection("exams").doc("exam003").set({
            ownerUid: "owner@school.com"
        });
        
        // Create result with both owner and grader
        await admin.collection("examResults").doc("exam003_S400").set({
            examId: "exam003",
            studentId: "S400",
            ownerUid: "owner@school.com",
            gradedByUid: "grader@school.com"
        });
        
        // Owner can read
        const ownerDb = testEnv.authenticatedContext("owner@school.com", {
            role: "teacher",
            email: "owner@school.com",
            orgId: "org123"
        }).firestore();
        
        await assertSucceeds(
            ownerDb.collection("examResults").doc("exam003_S400").get()
        );
        
        // Grader can also read
        const graderDb = testEnv.authenticatedContext("grader@school.com", {
            role: "teacher",
            email: "grader@school.com",
            orgId: "org123"
        }).firestore();
        
        await assertSucceeds(
            graderDb.collection("examResults").doc("exam003_S400").get()
        );
    });
});

if (require.main === module) {
    console.log("Run tests with: firebase emulator:start && npm run test:rules:m10");
}
