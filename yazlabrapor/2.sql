--
-- PostgreSQL database dump
--

\restrict 68pHghA9R9ctr8gJ0tgmimUnanxCKbQ4HGocIFa1TWlsJZHk9dUoDlwfP2CQKNs

-- Dumped from database version 18.0
-- Dumped by pg_dump version 18.0

-- Started on 2025-10-30 16:50:37

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- TOC entry 6 (class 2615 OID 16394)
-- Name: bilgisayar; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA bilgisayar;


ALTER SCHEMA bilgisayar OWNER TO postgres;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- TOC entry 223 (class 1259 OID 16646)
-- Name: bolum; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.bolum (
    bolum_id integer NOT NULL,
    bolum_adi character varying(100) NOT NULL
);


ALTER TABLE bilgisayar.bolum OWNER TO postgres;

--
-- TOC entry 222 (class 1259 OID 16645)
-- Name: bolum_bolum_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.bolum_bolum_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.bolum_bolum_id_seq OWNER TO postgres;

--
-- TOC entry 5123 (class 0 OID 0)
-- Dependencies: 222
-- Name: bolum_bolum_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.bolum_bolum_id_seq OWNED BY bilgisayar.bolum.bolum_id;


--
-- TOC entry 227 (class 1259 OID 16678)
-- Name: ders; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.ders (
    ders_id integer NOT NULL,
    ders_kodu character varying(20) NOT NULL,
    ders_adi character varying(100) NOT NULL,
    sinif integer,
    donem character varying(20),
    bolum_id integer,
    hoca_adi text,
    ders_turu text
);


ALTER TABLE bilgisayar.ders OWNER TO postgres;

--
-- TOC entry 226 (class 1259 OID 16677)
-- Name: ders_ders_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.ders_ders_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.ders_ders_id_seq OWNER TO postgres;

--
-- TOC entry 5124 (class 0 OID 0)
-- Dependencies: 226
-- Name: ders_ders_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.ders_ders_id_seq OWNED BY bilgisayar.ders.ders_id;


--
-- TOC entry 229 (class 1259 OID 16731)
-- Name: derslik; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.derslik (
    derslik_id integer NOT NULL,
    bolum_id integer,
    derslik_adi character varying(100) NOT NULL,
    kapasite integer NOT NULL,
    sira_sayisi integer,
    sutun_sayisi integer,
    oturma_tipi character varying(20),
    derslik_kodu character varying(64)
);


ALTER TABLE bilgisayar.derslik OWNER TO postgres;

--
-- TOC entry 228 (class 1259 OID 16730)
-- Name: derslik_derslik_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.derslik_derslik_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.derslik_derslik_id_seq OWNER TO postgres;

--
-- TOC entry 5125 (class 0 OID 0)
-- Dependencies: 228
-- Name: derslik_derslik_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.derslik_derslik_id_seq OWNED BY bilgisayar.derslik.derslik_id;


--
-- TOC entry 225 (class 1259 OID 16657)
-- Name: kullanici; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.kullanici (
    id integer NOT NULL,
    ad character varying(50),
    soyad character varying(50),
    email character varying(255) NOT NULL,
    sifre_hash character varying(255) NOT NULL,
    rol character varying(20) NOT NULL,
    bolum_id integer,
    CONSTRAINT kullanici_rol_check CHECK (((rol)::text = ANY ((ARRAY['admin'::character varying, 'koordinator'::character varying])::text[])))
);


ALTER TABLE bilgisayar.kullanici OWNER TO postgres;

--
-- TOC entry 224 (class 1259 OID 16656)
-- Name: kullanici_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.kullanici_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.kullanici_id_seq OWNER TO postgres;

--
-- TOC entry 5126 (class 0 OID 0)
-- Dependencies: 224
-- Name: kullanici_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.kullanici_id_seq OWNED BY bilgisayar.kullanici.id;


--
-- TOC entry 233 (class 1259 OID 16791)
-- Name: ogrenci; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.ogrenci (
    ogrenci_id integer NOT NULL,
    ogrenci_no character varying(20) NOT NULL,
    ad_soyad character varying(100) NOT NULL,
    sinif integer,
    bolum_id integer
);


ALTER TABLE bilgisayar.ogrenci OWNER TO postgres;

--
-- TOC entry 235 (class 1259 OID 16808)
-- Name: ogrenci_ders; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.ogrenci_ders (
    id integer NOT NULL,
    ogrenci_id integer,
    ders_id integer
);


ALTER TABLE bilgisayar.ogrenci_ders OWNER TO postgres;

--
-- TOC entry 234 (class 1259 OID 16807)
-- Name: ogrenci_ders_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.ogrenci_ders_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.ogrenci_ders_id_seq OWNER TO postgres;

--
-- TOC entry 5127 (class 0 OID 0)
-- Dependencies: 234
-- Name: ogrenci_ders_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.ogrenci_ders_id_seq OWNED BY bilgisayar.ogrenci_ders.id;


--
-- TOC entry 232 (class 1259 OID 16790)
-- Name: ogrenci_ogrenci_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.ogrenci_ogrenci_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.ogrenci_ogrenci_id_seq OWNER TO postgres;

--
-- TOC entry 5128 (class 0 OID 0)
-- Dependencies: 232
-- Name: ogrenci_ogrenci_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.ogrenci_ogrenci_id_seq OWNED BY bilgisayar.ogrenci.ogrenci_id;


--
-- TOC entry 237 (class 1259 OID 16848)
-- Name: oturma_plani; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.oturma_plani (
    plan_id integer NOT NULL,
    sinav_id integer,
    ogrenci_id integer,
    derslik_adi character varying(100),
    sira integer,
    sutun integer
);


ALTER TABLE bilgisayar.oturma_plani OWNER TO postgres;

--
-- TOC entry 236 (class 1259 OID 16847)
-- Name: oturma_plani_plan_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.oturma_plani_plan_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.oturma_plani_plan_id_seq OWNER TO postgres;

--
-- TOC entry 5129 (class 0 OID 0)
-- Dependencies: 236
-- Name: oturma_plani_plan_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.oturma_plani_plan_id_seq OWNED BY bilgisayar.oturma_plani.plan_id;


--
-- TOC entry 231 (class 1259 OID 16765)
-- Name: sinav; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.sinav (
    sinav_id integer NOT NULL,
    ders_id integer,
    derslik_id integer,
    tarih date NOT NULL,
    saat time without time zone NOT NULL,
    sure integer DEFAULT 75
);


ALTER TABLE bilgisayar.sinav OWNER TO postgres;

--
-- TOC entry 221 (class 1259 OID 16525)
-- Name: sinav_derslik; Type: TABLE; Schema: bilgisayar; Owner: postgres
--

CREATE TABLE bilgisayar.sinav_derslik (
    id integer NOT NULL,
    sinav_id integer,
    derslik_id integer
);


ALTER TABLE bilgisayar.sinav_derslik OWNER TO postgres;

--
-- TOC entry 220 (class 1259 OID 16524)
-- Name: sinav_derslik_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.sinav_derslik_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.sinav_derslik_id_seq OWNER TO postgres;

--
-- TOC entry 5130 (class 0 OID 0)
-- Dependencies: 220
-- Name: sinav_derslik_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.sinav_derslik_id_seq OWNED BY bilgisayar.sinav_derslik.id;


--
-- TOC entry 230 (class 1259 OID 16764)
-- Name: sinav_sinav_id_seq; Type: SEQUENCE; Schema: bilgisayar; Owner: postgres
--

CREATE SEQUENCE bilgisayar.sinav_sinav_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE bilgisayar.sinav_sinav_id_seq OWNER TO postgres;

--
-- TOC entry 5131 (class 0 OID 0)
-- Dependencies: 230
-- Name: sinav_sinav_id_seq; Type: SEQUENCE OWNED BY; Schema: bilgisayar; Owner: postgres
--

ALTER SEQUENCE bilgisayar.sinav_sinav_id_seq OWNED BY bilgisayar.sinav.sinav_id;


--
-- TOC entry 4898 (class 2604 OID 16649)
-- Name: bolum bolum_id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.bolum ALTER COLUMN bolum_id SET DEFAULT nextval('bilgisayar.bolum_bolum_id_seq'::regclass);


--
-- TOC entry 4900 (class 2604 OID 16681)
-- Name: ders ders_id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.ders ALTER COLUMN ders_id SET DEFAULT nextval('bilgisayar.ders_ders_id_seq'::regclass);


--
-- TOC entry 4901 (class 2604 OID 16734)
-- Name: derslik derslik_id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.derslik ALTER COLUMN derslik_id SET DEFAULT nextval('bilgisayar.derslik_derslik_id_seq'::regclass);


--
-- TOC entry 4899 (class 2604 OID 16660)
-- Name: kullanici id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.kullanici ALTER COLUMN id SET DEFAULT nextval('bilgisayar.kullanici_id_seq'::regclass);


--
-- TOC entry 4904 (class 2604 OID 16794)
-- Name: ogrenci ogrenci_id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.ogrenci ALTER COLUMN ogrenci_id SET DEFAULT nextval('bilgisayar.ogrenci_ogrenci_id_seq'::regclass);


--
-- TOC entry 4905 (class 2604 OID 16811)
-- Name: ogrenci_ders id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.ogrenci_ders ALTER COLUMN id SET DEFAULT nextval('bilgisayar.ogrenci_ders_id_seq'::regclass);


--
-- TOC entry 4906 (class 2604 OID 16851)
-- Name: oturma_plani plan_id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.oturma_plani ALTER COLUMN plan_id SET DEFAULT nextval('bilgisayar.oturma_plani_plan_id_seq'::regclass);


--
-- TOC entry 4902 (class 2604 OID 16768)
-- Name: sinav sinav_id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.sinav ALTER COLUMN sinav_id SET DEFAULT nextval('bilgisayar.sinav_sinav_id_seq'::regclass);


--
-- TOC entry 4897 (class 2604 OID 16528)
-- Name: sinav_derslik id; Type: DEFAULT; Schema: bilgisayar; Owner: postgres
--

ALTER TABLE ONLY bilgisayar.sinav_derslik ALTER COLUMN id SET DEFAULT nextval('bilgisayar.sinav_derslik_id_seq'::regclass);


--
-- TOC entry 5103 (class 0 OID 16646)
-- Dependencies: 223
-- Data for Name: bolum; Type: TABLE DATA; Schema: bilgisayar; Owner: postgres
--

