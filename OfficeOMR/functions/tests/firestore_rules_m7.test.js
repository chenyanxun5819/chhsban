const fs = require('fs');
const path = require('path');
const {
  initializeTestEnvironment,
  assertFails,
  assertSucceeds,
} = require('@firebase/rules-unit-testing');
const { doc, getDoc, setDoc } = require('firebase/firestore');

describe('M7 Firestore rules - exams/examResults', function () {
  this.timeout(30000);

  let testEnv;

  before(async () => {
    const projectId = 'officeomr-fe542';
    const rules = fs.readFileSync(path.resolve(__dirname, '../../firestore.rules'), 'utf8');
    testEnv = await initializeTestEnvironment({
      projectId,
      firestore: { rules },
    });

    await testEnv.withSecurityRulesDisabled(async (ctx) => {
      const db = ctx.firestore();
      await setDoc(doc(db, 'allowedUsers', 'teacher1@test.com'), {
        email: 'teacher1@test.com',
        uid: 'teacher-uid-1',
        role: 'teacher',
        orgId: 'chhs',
        active: true,
      });
      await setDoc(doc(db, 'allowedUsers', 'teacher2@test.com'), {
        email: 'teacher2@test.com',
        uid: 'teacher-uid-2',
        role: 'teacher',
        orgId: 'chhs',
        active: false,
      });
      await setDoc(doc(db, 'jobs', 'job-owned-by-teacher1'), {
        uid: 'teacher-uid-1',
        answerKey: { answers: ['A', 'B'] },
      });
      await setDoc(doc(db, 'exams', 'exam-1'), {
        uid: 'teacher-uid-1',
        title: 'exam',
      });
      await setDoc(doc(db, 'examResults', 'result-1'), {
        examId: 'exam-1',
        uid: 'teacher-uid-1',
      });
    });
  });

  after(async () => {
    await testEnv.cleanup();
  });

  afterEach(async () => {
    await testEnv.clearFirestore();
    await testEnv.withSecurityRulesDisabled(async (ctx) => {
      const db = ctx.firestore();
      await setDoc(doc(db, 'allowedUsers', 'teacher1@test.com'), {
        email: 'teacher1@test.com',
        uid: 'teacher-uid-1',
        role: 'teacher',
        orgId: 'chhs',
        active: true,
      });
      await setDoc(doc(db, 'allowedUsers', 'teacher2@test.com'), {
        email: 'teacher2@test.com',
        uid: 'teacher-uid-2',
        role: 'teacher',
        orgId: 'chhs',
        active: false,
      });
      await setDoc(doc(db, 'jobs', 'job-owned-by-teacher1'), {
        uid: 'teacher-uid-1',
        answerKey: { answers: ['A', 'B'] },
      });
      await setDoc(doc(db, 'exams', 'exam-1'), {
        uid: 'teacher-uid-1',
        title: 'exam',
      });
      await setDoc(doc(db, 'examResults', 'result-1'), {
        examId: 'exam-1',
        uid: 'teacher-uid-1',
      });
    });
  });

  it('unauthenticated user cannot read exams', async () => {
    const db = testEnv.unauthenticatedContext().firestore();
    await assertFails(getDoc(doc(db, 'exams', 'exam-1')));
  });

  it('active teacher cannot read exams directly', async () => {
    const db = testEnv.authenticatedContext('teacher-uid-1', {
      role: 'teacher',
      orgId: 'chhs',
      email: 'teacher1@test.com',
    }).firestore();
    await assertFails(getDoc(doc(db, 'exams', 'exam-1')));
  });

  it('active teacher cannot read examResults directly', async () => {
    const db = testEnv.authenticatedContext('teacher-uid-1', {
      role: 'teacher',
      orgId: 'chhs',
      email: 'teacher1@test.com',
    }).firestore();
    await assertFails(getDoc(doc(db, 'examResults', 'result-1')));
  });

  it('active teacher can read own job', async () => {
    const db = testEnv.authenticatedContext('teacher-uid-1', {
      role: 'teacher',
      orgId: 'chhs',
      email: 'teacher1@test.com',
    }).firestore();
    await assertSucceeds(getDoc(doc(db, 'jobs', 'job-owned-by-teacher1')));
  });

  it('inactive teacher cannot read even own job', async () => {
    const db = testEnv.authenticatedContext('teacher-uid-2', {
      role: 'teacher',
      orgId: 'chhs',
      email: 'teacher2@test.com',
    }).firestore();
    await assertFails(getDoc(doc(db, 'jobs', 'job-owned-by-teacher1')));
  });
});
