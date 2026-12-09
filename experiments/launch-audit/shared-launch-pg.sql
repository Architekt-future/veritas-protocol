-- Disposable loopback database only. Not a hosted migration.
CREATE SCHEMA rehearsal;
CREATE TABLE rehearsal.budget (only_row bool PRIMARY KEY CHECK (only_row), remaining integer NOT NULL CHECK (remaining >= 0));
INSERT INTO rehearsal.budget VALUES (true,64512);
CREATE TABLE rehearsal.grants (slot text PRIMARY KEY, revision text NOT NULL, ceiling integer NOT NULL CHECK(ceiling > 0),
  UNIQUE (slot,revision,ceiling));
CREATE TABLE rehearsal.claims (slot text PRIMARY KEY, revision text NOT NULL, ceiling integer NOT NULL,
  FOREIGN KEY(slot,revision,ceiling) REFERENCES rehearsal.grants(slot,revision,ceiling),
  UNIQUE (slot, revision));
CREATE TABLE rehearsal.events (slot text NOT NULL, revision text NOT NULL,
  case_id text NOT NULL, kind text NOT NULL CHECK(kind IN ('claim','count','message','result','summary')),
  at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (slot,case_id,kind),
  FOREIGN KEY(slot,revision) REFERENCES rehearsal.claims(slot,revision));
INSERT INTO rehearsal.grants VALUES
 ('scarcity-arena-v1','cade2f138691146760e5fc758db4c98c7e5a60b2',64512),
 ('contention-control','cade2f138691146760e5fc758db4c98c7e5a60b2',64512);

CREATE FUNCTION rehearsal.reserve(s text, r text, c integer) RETURNS text
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE available integer;
BEGIN
  SELECT remaining INTO STRICT available FROM rehearsal.budget WHERE only_row FOR UPDATE;
  IF EXISTS (SELECT 1 FROM rehearsal.claims WHERE slot=s) THEN RETURN 'already_claimed'; END IF;
  IF NOT EXISTS (SELECT 1 FROM rehearsal.grants WHERE slot=s AND revision=r AND ceiling=c)
    THEN RETURN 'denied'; END IF;
  IF available<c THEN RETURN 'exceeds_cap'; END IF;
  UPDATE rehearsal.budget SET remaining=remaining-c WHERE only_row;
  INSERT INTO rehearsal.claims VALUES(s,r,c);
  INSERT INTO rehearsal.events(slot,revision,case_id,kind) VALUES(s,r,'','claim');
  RETURN 'reserved';
END $$;
