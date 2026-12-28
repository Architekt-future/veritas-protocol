import unittest
from veritas_completeness_checker import ContextCompletenessChecker

class RejectedGoalScopeTests(unittest.TestCase):
    A = 'Наша мета — не побудувати ШІ, який завжди погоджується з користувачем.'
    B = 'Не побудувати ШІ, який завжди йому заперечує.'
    C = 'І навіть не побудувати ШІ, який завжди має рацію.'
    D = 'ШІ завжди приховує докази.'

    def setUp(self):
        self.checker=ContextCompletenessChecker()

    def candidates(self,text):
        return [v[2] for v in self.checker._claim_candidates(text)]

    def test_explicit_rejected_goal_and_continuations(self):
        self.assertEqual(self.candidates(' '.join((self.A,self.B,self.C))),[])
        self.assertEqual(self.candidates('Моя мета — не створити модель, яка ніколи не відповідає на питання.'),[])

    def test_independent_claim_stays_flagged(self):
        for text in (' '.join((self.A,self.B,self.C,self.D)),self.A[:-1]+', але '+self.D,
            self.A[:-1]+', і '+self.D,self.A[:-1]+' і оператор завжди приховує докази.',
            self.A[:-1]+'; '+self.D,self.A+' '+self.B[:-1]+', та '+self.D,
            self.A+' '+self.B+' '+self.C+'; '+self.D):
            with self.subTest(text=text):
                self.assertTrue(any('приховує докази' in v for v in self.candidates(text)))

    def test_anchor_does_not_leak(self):
        self.assertIn(self.B,self.candidates(self.B))
        self.assertIn(self.B,self.candidates(self.A+' Працюємо далі. '+self.B))
        self.assertTrue(self.candidates(self.A.replace('не побудувати','побудувати')))
        self.assertTrue(self.candidates(self.A[:-1]+' завжди.'))
        self.assertTrue(self.candidates('Встановлено, що вдалося побудувати ШІ, який завжди погоджується з користувачем.'))

if __name__ == '__main__':
    unittest.main()
