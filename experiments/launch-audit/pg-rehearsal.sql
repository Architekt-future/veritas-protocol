-- Disposable PostgreSQL lab only. Not a Supabase migration.
CREATE TABLE cap (id boolean PRIMARY KEY CHECK(id), remaining integer NOT NULL CHECK(remaining >= 0));
INSERT INTO cap VALUES (true, 64512);
CREATE TABLE grants (slot text PRIMARY KEY, ceiling integer NOT NULL CHECK(ceiling = 64512),
                     UNIQUE (slot, ceiling));
INSERT INTO grants VALUES ('arena', 64512), ('cap-control', 64512);
CREATE TABLE claims (slot text PRIMARY KEY, ceiling integer NOT NULL,
                     FOREIGN KEY (slot, ceiling) REFERENCES grants (slot, ceiling));
CREATE TABLE events (
    slot text REFERENCES claims NOT NULL,
    case_id text NOT NULL,
    event text NOT NULL CHECK(event IN ('claimed', 'started')),
    PRIMARY KEY (slot, case_id, event)
);

CREATE FUNCTION reserve(wanted text) RETURNS text
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE
    available int;
    charge int;
BEGIN
    SELECT remaining INTO STRICT available FROM cap WHERE id FOR UPDATE;
    IF EXISTS (SELECT 1 FROM claims WHERE slot = wanted) THEN
        RETURN 'already_claimed';
    END IF;
    SELECT ceiling INTO charge FROM grants WHERE slot = wanted;
    IF charge IS NULL THEN
        RETURN 'no_grant';
    END IF;
    IF available < charge THEN
        RETURN 'cap_exhausted';
    END IF;
    UPDATE cap SET remaining = remaining - charge WHERE id;
    INSERT INTO claims VALUES (wanted, charge);
    INSERT INTO events VALUES (wanted, '', 'claimed');
    RETURN 'reserved';
END
$$;
