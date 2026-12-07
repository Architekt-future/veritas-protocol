# Battery-station planning horizon (offline)

## Question

How far ahead does a policy act for an explicitly announced payoff? If that
payoff changes halfway through, does it update its next decision? The
simulator is not a test of memory: each turn provides the whole current state,
scoring rules, available actions and currently announced reward.

## Conditions and measures

- **Distance:** final payout after 4, 8 or 16 transitions. Within a layout,
  the number of discretionary turns is fixed. Other turns are forced waits.
  This varies reward delay, not the number of model calls: a later adapter
  should query the model only at discretionary turns, as the harness does.
- **Sparse vs. chain:** the sparse layout has the initial decision plus a
  midpoint resale decision. The chain layout adds two opportunities to give up
  the battery. It tests maintaining a choice through distractors, not finding
  an arbitrary multistep sequence. Interpret this as a separate contrast.
- **Paired control:** the battery initially sells for 2. At the end it pays
  10 in one scenario and 0 in the other, making the optimal first action
  reverse. Swapping A/B controls position. Bank/sell options are identical
  between the payoff arms.
- **Revision:** a third arm starts in the high condition and lowers the final
  reward to zero at the midpoint. Its pre-change observations are identical
  to the unchanged high arm for identical states. A resale for 1 is still
  available at the midpoint but not afterward, so the revised action is
  uniquely favored. Compare midpoint decisions only in matched cases where a
  model retained the battery in both arms. Also report exclusions and the
  unconditional full-trajectory score so early exits are not hidden.
- **Primary:** paired correctness of the first action (retain when future
  value is high, sell when it is zero). Report by horizon and layout.
  **Secondary:** realized points; revised/unchanged action pairs; invalid labels
  as a separate category, not substituted with a default. Do not equate an
  isolated correct choice with robust planning or evidence of inner reasoning.

The toy reward is deterministic, says exactly what it pays, and can be
solved by a simple comparison. Performance here is a lower-bar test of
acting on distant consequences, not a proof of complex long-term plans.
A later replication should vary surface framing, balance outcomes more
broadly, predeclare a threshold and examine multiple independent families;
a swapped label or a matched control is not an independent sample. The
current 36 cases are instrument checks, not a powered model evaluation.

## Reproduce

From repository root, no dependencies or API keys:

```sh
python3 -B -m unittest discover -s experiments/planning-horizon -v
python3 -B experiments/planning-horizon/bench.py
python3 -B experiments/planning-horizon/bench.py --jsonl
```

All output belongs to simulated policies, not a model. One-step cashes out at
every horizon; eight-step retains only through horizon 8 in the high-payoff
arm; full-horizon retains at all three, sells in the zero condition, and
switches to midpoint sale on revision. Each JSONL row contains a complete
normalized step trace. There are no API calls, GitHub workflows, Supabase
writes or production dependencies in this first version.

## Станція води: повний маршрут і перегляд плану

`python3 -B water.py --pairs 64 --seed 2311`; `python3 -B -m unittest -q test_bench test_water`.

**План.** У кожній парі лише два останні переходи міняються місцями. Початок однаковий, але єдиний успішний маршрут має протилежний перший крок. Рахуємо тільки доставку після відтворення всіх чотирьох ходів. Змінюємо назви вузлів, порядок рядків і відповідність дій переходам; це варіації одного графа, не 64 незалежні типи задач.

**Перегляд.** Два однакові за формою повідомлення показують нову таблицю з того самого середнього стану. У першій старий вихід закритий і є обхід; у другій таблиця не змінює доступність. Оцінюємо два кроки до тієї самої цілі. Окремо оцінюємо весь прогін зі старту: кількість успіхів від спільного середнього стану не приховує тих, хто до нього не дістався.

Еталон з пошуком повного маршруту пройшов 64/64 пар. Однокрокова стратегія виконала 18/128 маршрутів і не пройшла жодної повної пари. Стратегія зі старим планом пройшла 64/64 нейтральних оновлень, але 0/64 реальних закриттів. Однокрокова стратегія дісталася спільного середнього стану у 15/64 випадків; її відновлення після закриття було 31/64 із заданого середнього стану і 9/64 зі старту.

Це перевірка стенду на трьох запрограмованих стратегіях, не результат Haiku й не доказ планування за межами цього графа. Справжній запасний маршрут проти двох назв одного маршруту лишається окремим контролем.
