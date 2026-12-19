begin;
select plan(5);

insert into unidades (id, nome) values
  ('00000000-0000-0000-0000-00000000001a', 'Escola A');

select lives_ok(
  $$insert into professores (id, unidade_id, nome) values
    ('00000000-0000-0000-0000-0000000000f1',
     '00000000-0000-0000-0000-00000000001a', 'Ana')$$,
  'professor sem dias de folga informados');
select is(
  (select dias_folga from professores
    where id = '00000000-0000-0000-0000-0000000000f1'),
  0, 'dias de folga começam em zero');
select lives_ok(
  $$update professores set dias_folga = 2
    where id = '00000000-0000-0000-0000-0000000000f1'$$,
  'aceita dias de folga entre 0 e 6');
select throws_ok(
  $$update professores set dias_folga = 7
    where id = '00000000-0000-0000-0000-0000000000f1'$$,
  '23514', null, 'recusa dias de folga fora de 0 a 6');
select lives_ok(
  $$insert into regras (unidade_id, tipo, hard) values
    ('00000000-0000-0000-0000-00000000001a', 'folgas_professor', true)$$,
  'aceita a regra folgas_professor');

select * from finish();
rollback;
